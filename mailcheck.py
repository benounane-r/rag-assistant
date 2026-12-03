"""List every indexed email involving a name, newest first.
Usage: python mailcheck.py abdelati"""
import sys

from src.index import load_index
from src.mailsearch import _when, norm, people_tokens

index, chunks = load_index()
parts = norm(" ".join(sys.argv[1:])).split()
rows = {}
for c in chunks:
    if c.get("source") != "mail":
        continue
    toks = people_tokens(c.get("author")) | people_tokens(c.get("to"))
    if any(p in t for p in parts for t in toks):
        rows.setdefault(c["doc_id"], c)
print(f"{len(rows)} email(s) match {parts}\n")
for c in sorted(rows.values(), key=_when, reverse=True):
    print((c.get("date") or "no date")[:19], "|", (c.get("author") or "")[:42], "|", c["title"][:50])