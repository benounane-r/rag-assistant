"""Mail-aware retrieval: find emails by person and by date.

Plain semantic search cannot answer "my last email with X": names are weak
signals for an embedding model, and "last" is about dates, not meaning. This
module matches people by (fuzzy) name and sorts by date when asked."""
import re
import unicodedata
from datetime import datetime, timezone
from difflib import SequenceMatcher
from functools import lru_cache

import numpy as np

from src.config import MY_NAMES

STOP = set("""what was were are the and for with from about this that have has did does
you your mine last latest recent newest first email emails mail mails message messages
chat chats talk talked conversation send sent receive received wrote write written reply
replied replies hoca professor prof instructor teacher regarding when who which where
whats""".split())

GENERIC = set("""service services support noreply reply team info admin news help mail
notifications notification account accounts office classroom google microsoft outlook
update updates""".split())
CUE = re.compile(r"\b(e-?mails?|mails?|messages?|wrote|write|sent|send|said|say|says|"
                 r"reply|replied|chat|talk|talked|hoca|professor|prof|instructor|teacher|"
                 r"announcements?|told|tell|from)\b|what'?s new")
RECENT = re.compile(r"\b(last|latest|recent|newest|most recent|en son|son)\b|what'?s new")
MAILISH = re.compile(r"\b(e-?mails?|mails?|messages?|sent|send|wrote|replied|"
                     r"announcements?)\b|what'?s new")
SENT = re.compile(r"\b(send|sent|wrote|write)\b")
RECEIVED = re.compile(r"\b(received?|got|from)\b")
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.lower().replace("ı", "i")


def words(s, n=3):
    return re.findall(r"[a-z]{%d,}" % n, norm(s))


@lru_cache(maxsize=None)
def people_tokens(field):
    """Name words from a From/To field. Uses display names; falls back to the
    address local part only when a person has no display name."""
    toks = set()
    for piece in re.split(r"[;,]", field or ""):
        name = re.sub(r"<[^>]*>|\S+@\S+", " ", piece)
        found = set(words(name))
        if not found:
            m = re.search(r"<([^>]+)>|(\S+@\S+)", piece)
            if m:
                found = set(words((m.group(1) or m.group(2)).split("@")[0]))
        toks |= found
    return frozenset(toks - GENERIC)


def _people(c):
    return people_tokens(c.get("author")) | people_tokens(c.get("to"))


def _when(c):
    try:
        d = datetime.fromisoformat(c.get("date") or "")
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return EPOCH


def mail_filter(query, chunks):
    """Return (chunk indices, wants_recent) or None if the query isn't mail-ish."""
    q = norm(query)
    mail_idx = [i for i, c in enumerate(chunks) if c.get("source") == "mail"]
    if not mail_idx:
        return None
    recent = bool(RECENT.search(q))
    qtoks = [t for t in re.findall(r"[a-z]{4,}", q)
             if t not in STOP and t not in MY_NAMES]
    known = set()
    for i in mail_idx:
        known |= _people(chunks[i])
    matched = {k for t in qtoks for k in known
               if len(k) >= 4 and (t == k or SequenceMatcher(None, t, k).ratio() >= 0.82)}
    idxs = None
    if matched:
        cand = [i for i in mail_idx if matched & _people(chunks[i])]
        strong = any(len(matched & _people(chunks[i])) >= 2 for i in cand)   # first + last name
        if cand and (CUE.search(q) or strong):
            idxs = cand
    if idxs is None and recent and MAILISH.search(q):
        idxs = mail_idx
    if idxs is None:
        return None
    me = set(MY_NAMES)
    mine = lambda i: bool(me & people_tokens(chunks[i].get("author")))
    if SENT.search(q):
        idxs = [i for i in idxs if mine(i)] or idxs
    elif RECEIVED.search(q):
        idxs = [i for i in idxs if not mine(i)] or idxs
    return idxs, recent


SINGLE = re.compile(r"\b(last|latest|most recent|newest)\b")
PLURAL = re.compile(r"what'?s new|\b(e-?mails|messages|announcements|mails)\b")


def _latest(idxs, chunks, top_k, n_mails=3, per_mail=2):
    by_doc = {}
    for i in idxs:
        by_doc.setdefault(chunks[i]["doc_id"], []).append(i)
    docs = sorted(by_doc.values(), key=lambda ii: _when(chunks[ii[0]]), reverse=True)
    out = []
    for ii in docs[:n_mails]:
        out += [(1.0, chunks[i]) for i in ii[:per_mail]]
    return out[:top_k]


def _rank(query, idxs, index, chunks, model, top_k):
    q = model.encode([query], normalize_embeddings=True).astype("float32")[0]
    vecs = np.vstack([index.reconstruct(int(i)) for i in idxs])
    scores = vecs @ q
    order = np.argsort(-scores)[:top_k]
    return [(float(scores[o]), chunks[idxs[o]]) for o in order]


def mail_search(query, index, chunks, model, top_k=6):
    """Hits like search(): [(score, chunk)], or None if normal search should run."""
    found = mail_filter(query, chunks)
    if not found or not found[0]:
        return None
    idxs, recent = found
    if recent:
        q = norm(query)
        if SINGLE.search(q) and not PLURAL.search(q):
            return _latest(idxs, chunks, top_k, n_mails=1, per_mail=3)   # code picks THE last email
        return _latest(idxs, chunks, top_k, n_mails=5, per_mail=1)      # short newest-first list
    return _rank(query, idxs, index, chunks, model, top_k)


# --- source routing: "from OIS", "in LMS" ... -------------------------------
EXPLICIT = {
    "ois": re.compile(r"\bois\b"),
    "lms": re.compile(r"\b(lms|mylms)\b"),
}
# "my grade / my gpa / my transcript..." are answered by the student system
PERSONAL_RECORD = re.compile(
    r"\bmy\b.*\b(grades?|gpa|transcript|attendance|timetable|schedule|ects|credits?)\b"
    r"|\b(grades?|gpa|transcript|attendance)\b.*\bin ois\b")


def source_hint(query, chunks):
    q = norm(query)
    for src, rx in EXPLICIT.items():
        if rx.search(q) and any(c.get("source") == src for c in chunks):
            return src
    if PERSONAL_RECORD.search(q) and any(c.get("source") == "ois" for c in chunks):
        return "ois"
    return None


def retrieve(query, index, chunks, model, top_k=5):
    """What the assistant actually does: pick the source the user named,
    else mail-aware search, else plain semantic search."""
    from src.index import search
    src = source_hint(query, chunks)
    if src:
        idxs = [i for i, c in enumerate(chunks) if c.get("source") == src]
        if idxs:
            # grade tables are split across chunks: give the model more of the page
            return _rank(query, idxs, index, chunks, model, max(top_k, 10))
    return (mail_search(query, index, chunks, model, top_k)
            or search(query, index, chunks, model, top_k=top_k))