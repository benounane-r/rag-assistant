"""Sync MyLMS and OIS into data/raw/ using a real browser window.

    python sync_web.py lms    # download course files + save course pages as text
    python sync_web.py ois    # save the OIS pages you open (transcript, schedule...)

You sign in yourself in the browser window (passwords never touch this script).
The browser profile in ./browser_profile keeps you signed in between runs, so
treat that folder like a password: it is git-ignored, never share it.
Only reads pages (GET requests). Never clicks buttons or submits forms."""
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlparse

from playwright.sync_api import Error as PWError
from playwright.sync_api import sync_playwright

PROFILE = "browser_profile"
LMS_DIR = Path("data/raw/lms")
OIS_DIR = Path("data/raw/ois")
COURSES_FILE = Path("data/lms_courses.json")
HEADLESS = os.environ.get("SYNC_HEADLESS") == "1"      # only used for testing

DOC_EXT = {".pdf", ".pptx", ".docx", ".txt"}            # formats the loader can read
SKIP = ("logout", "signout", "sign-out", "log-out", "cikis", "çıkış",
        "delete", "remove", "/sil", "unsubscribe")
MAX_PAGES, MAX_DEPTH, DELAY = 40, 2, 0.5                # per course; be polite


def slug(s, n=80):
    s = " ".join((s or "").split())
    return re.sub(r"[^\w\-. ]+", "_", s).strip(" ._")[:n] or "page"


def open_browser(p):
    """Prefer the Google Chrome installed on this PC (behaves like your normal
    browser); fall back to Playwright's bundled Chromium."""
    opts = dict(headless=HEADLESS, accept_downloads=True)
    try:
        ctx = p.chromium.launch_persistent_context(
            PROFILE + "_chrome", channel="chrome", **opts)
    except PWError:
        ctx = p.chromium.launch_persistent_context(PROFILE, **opts)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    return ctx, page


def live_page(ctx):
    """The newest tab that is still open and not blank (login pop-ups close)."""
    try:
        pages = list(ctx.pages)
    except PWError:
        return None
    for pg in reversed(pages):
        try:
            if not pg.is_closed() and pg.url not in ("", "about:blank"):
                return pg
        except PWError:
            continue
    return None


def go_to_site(page, label):
    url = input(f"Paste the web address of {label} (the login or home page): ").strip()
    if url and not url.startswith("http"):
        url = "https://" + url
    if url:
        page.goto(url, wait_until="domcontentloaded")


def links_on(page):
    items = page.eval_on_selector_all(
        "a[href]", "els => els.map(e => ({href: e.href, "
                   "text: (e.innerText || e.title || '').trim()}))")
    out, seen = [], set()
    for it in items:
        href = it["href"].split("#")[0]
        if not href.startswith("http") or href in seen:
            continue
        seen.add(href)
        out.append({"href": href, "text": " ".join(it["text"].split())})
    return out


def looks_like_file(url):
    ext = Path(urlparse(url).path).suffix.lower()
    return ext in DOC_EXT or re.search(
        r"download|attachment|pluginfile|getfile|file\.php", url, re.I)


def try_download(ctx, url, folder):
    """Save url as a file if the server returns one. Returns saved path or None."""
    try:
        r = ctx.request.get(url)
    except Exception:
        return None
    ctype = r.headers.get("content-type", "")
    if not r.ok or "text/html" in ctype:
        return None
    cd = r.headers.get("content-disposition", "")
    m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd, re.I)
    name = unquote(m.group(1)) if m else unquote(Path(urlparse(url).path).name)
    name = slug(name, 120)
    if Path(name).suffix.lower() not in DOC_EXT:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / name
    if not dest.exists():
        dest.write_bytes(r.body())
    return dest


def page_text(page):
    parts = []
    for fr in page.frames:                       # OIS often uses iframes
        try:
            t = fr.inner_text("body").strip()
            if t:
                parts.append(t)
        except Exception:
            pass
    return "\n\n".join(parts)


def settle(page):
    try:
        page.wait_for_load_state("networkidle", timeout=5000)
    except Exception:
        pass


def ensure_logged_in(page, url):
    page.goto(url, wait_until="domcontentloaded")
    settle(page)
    if page.query_selector("input[type=password]"):
        input("Please log in in the browser window, then press Enter here... ")
        page.goto(url, wait_until="domcontentloaded")
        settle(page)


def crawl_course(ctx, page, name, start_url):
    folder = LMS_DIR / slug(name)
    queue, seen, n_pages, n_files = [(start_url, 0)], set(), 0, 0
    while queue and n_pages < MAX_PAGES:
        url, depth = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        if looks_like_file(url) and try_download(ctx, url, folder):
            n_files += 1
            continue
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
        except Exception:
            continue                              # e.g. the link was a download
        settle(page)
        n_pages += 1
        text = page_text(page)
        if len(text) > 200:
            title = page.title() or Path(urlparse(url).path).name
            h = hashlib.md5(url.encode()).hexdigest()[:6]
            header = (f"MyLMS page: {title}\nCourse: {name}\nURL: {url}\n"
                      f"Saved: {datetime.now().isoformat(timespec='seconds')}\n\n")
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{slug(title, 60)}_{h}.txt").write_text(
                header + text, encoding="utf-8")
        if depth < MAX_DEPTH:
            site = urlparse(start_url).netloc
            for ln in links_on(page):
                low = (ln["href"] + " " + ln["text"]).lower()
                if (urlparse(ln["href"]).netloc == site and ln["href"] not in seen
                        and not any(w in low for w in SKIP)):
                    queue.append((ln["href"], depth + 1))
        time.sleep(DELAY)
    print(f"  {name}: {n_files} files, {n_pages} pages saved -> {folder}")


def pick_courses(page):
    base = urlparse(page.url).netloc
    cands = [l for l in links_on(page)
             if urlparse(l["href"]).netloc == base and l["text"]
             and not any(w in (l["href"] + l["text"]).lower() for w in SKIP)]
    print("\nLinks on this page:")
    for i, l in enumerate(cands, 1):
        print(f"{i:3d}. {l['text'][:60]:60s} {l['href'][:70]}")
    raw = input("\nType the numbers of YOUR COURSES (e.g. 3,4,5) or 'all': ").strip()
    chosen = cands if raw.lower() == "all" else [
        cands[int(x) - 1] for x in re.findall(r"\d+", raw) if 0 < int(x) <= len(cands)]
    return [{"name": c["text"], "url": c["href"]} for c in chosen]


def run_lms():
    with sync_playwright() as p:
        ctx, page = open_browser(p)
        if COURSES_FILE.exists():
            courses = json.loads(COURSES_FILE.read_text(encoding="utf-8"))
            ensure_logged_in(page, courses[0]["url"])
        else:
            go_to_site(page, "MyLMS")
            input("In the browser window: log in to MyLMS and open the page that "
                  "LISTS your courses. Then press Enter here... ")
            courses = pick_courses(page)
            COURSES_FILE.parent.mkdir(parents=True, exist_ok=True)
            COURSES_FILE.write_text(json.dumps(courses, indent=2, ensure_ascii=False),
                                    encoding="utf-8")
        print(f"\nSyncing {len(courses)} course(s)...")
        for c in courses:
            crawl_course(ctx, page, c["name"], c["url"])
        try:
            ctx.close()
        except PWError:
            pass


def run_capture(label, out_dir, site):
    OIS_DIR = out_dir
    OIS_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx, page = open_browser(p)
        go_to_site(page, site)
        last_url = page.url
        print("Log in to " + label + " in the browser window. Open a page you want the "
              "assistant to know (transcript, schedule, grades, attendance...).")
        while True:
            cmd = input("\nPress Enter to SAVE the page you are looking at, "
                        "or type q to finish: ").strip().lower()
            if cmd == "q":
                break
            cur = live_page(ctx)
            if cur is None:
                print("  The browser window was closed. Reopening it: log in again "
                      "if asked, open the page you want, then press Enter here.")
                ctx, page = open_browser(p)
                if last_url and last_url != "about:blank":
                    page.goto(last_url, wait_until="domcontentloaded")
                continue
            try:
                settle(cur)
                title, text = cur.title() or f"{label} page", page_text(cur)
                last_url = cur.url
            except PWError:
                print("  That page closed while saving. Open it again and retry.")
                continue
            if len(text) < 50:
                print("  Page looks empty; wait until it has loaded, then retry.")
                continue
            header = (f"{label} page: {title}\nURL: {cur.url}\n"
                      f"Saved: {datetime.now().isoformat(timespec='seconds')}\n\n")
            dest = OIS_DIR / f"{slug(title)}_{hashlib.md5(cur.url.encode()).hexdigest()[:6]}.txt"
            dest.write_text(header + text, encoding="utf-8")
            print(f"  saved {len(text)} characters -> {dest}")
        try:
            ctx.close()
        except PWError:
            pass


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "lms":
        run_lms()
    elif mode == "ois":
        run_capture("OIS", Path("data/raw/ois"), "OIS")
    elif mode == "lmspage":
        run_capture("MyLMS", Path("data/raw/lms/captured"), "LMS")
    else:
        print("usage: python sync_web.py lms | ois | lmspage")