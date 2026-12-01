import json
import mailbox
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from pathlib import Path
from bs4 import BeautifulSoup
from src.schema import Doc

MAX_CHARS = 20000

def _parse(f):
    return BytesParser(policy=policy.default).parse(f)

def _clean(text):
    lines = [l for l in text.splitlines() if not l.strip().startswith(">")]
    return "\n".join(lines).strip()[:MAX_CHARS]

def _html_to_text(html):
    return BeautifulSoup(html, "html.parser").get_text(" ", strip=True)

def _body(msg):
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    try:
        text = part.get_content()
    except Exception:
        return ""
    if part.get_content_type() == "text/html":
        text = _html_to_text(text)
    return _clean(text)

def _iso(value):
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    try:
        return parsedate_to_datetime(str(value)).isoformat()
    except Exception:
        return None

def _make_doc(key, subject, sender, to, date, body, attachments):
    if not body:
        return None
    text = f"From: {sender}\nTo: {to}\nDate: {date}\nSubject: {subject}\n\n{body}"
    return Doc(id=f"mail:{key}", source="mail", title=subject, text=text,
               date=date, author=sender,
               meta={"to": to, "attachments": attachments})

def _eml_to_doc(msg, key):
    attachments = [p.get_filename() for p in msg.iter_attachments()
                   if p.get_filename()]
    return _make_doc(str(msg["Message-ID"] or key),
                     str(msg["Subject"] or "(no subject)"),
                     str(msg["From"] or ""), str(msg["To"] or ""),
                     _iso(msg["Date"]), _body(msg), attachments)

def _msg_file_to_doc(path):
    import extract_msg          # pip install extract-msg (only needed for .msg)
    m = extract_msg.Message(str(path))
    try:
        body = m.body or ""
        if not body.strip() and m.htmlBody:
            html = m.htmlBody
            if isinstance(html, bytes):
                html = html.decode("utf-8", errors="ignore")
            body = _html_to_text(html)
        attachments = [getattr(a, "longFilename", None) or getattr(a, "shortFilename", None)
                       for a in (m.attachments or [])]
        return _make_doc(str(m.messageId or path.name),
                         str(m.subject or "(no subject)"),
                         str(m.sender or ""), str(m.to or ""),
                         _iso(m.date), _clean(body),
                         [a for a in attachments if a])
    finally:
        m.close()

def load_mail(folder):
    docs, seen = [], set()

    def add(d):
        if d and d.id not in seen:
            seen.add(d.id)
            docs.append(d)

    for path in Path(folder).rglob("*"):
        ext = path.suffix.lower()
        try:
            if ext == ".eml":
                with open(path, "rb") as f:
                    add(_eml_to_doc(_parse(f), path.name))
            elif ext == ".msg":
                add(_msg_file_to_doc(path))
            elif ext == ".jsonl":
                for line in path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        r = json.loads(line)
                        name = r.get("from_name") or ""
                        sender = f'{name} <{r["from"]}>' if name else r["from"]
                        add(_make_doc(r["id"], r["subject"], sender, r["to"],
                                      r["date"], r["body"], r["attachments"]))
            elif ext == ".mbox":
                box = mailbox.mbox(str(path), factory=_parse)
                for i, msg in enumerate(box):
                    try:
                        add(_eml_to_doc(msg, f"{path.name}#{i}"))
                    except Exception as e:
                        print(f"skip message {i} in {path.name}: {e}")
        except Exception as e:
            print(f"skip {path.name}: {e}")
    return docs