"""What is actually in the index?  python sources.py        -> counts + titles
                                   python sources.py 88    -> where does '88' appear?"""
import json, re, sys
sys.stdout.reconfigure(encoding="utf-8")
from collections import Counter
from src.index import load_index

res = load_index()
chunks = next(x for x in (res if isinstance(res, tuple) else (res,)) if isinstance(x, list))
print("chunks by source:", dict(Counter(c.get("source") for c in chunks)))
for src in ("ois", "lms"):
    titles = sorted({c["title"] for c in chunks if c.get("source") == src})
    print(f"\n{src.upper()} documents ({len(titles)}):")
    for t in titles[:40]:
        print("  -", t)
if len(sys.argv) > 1:
    rx = re.compile(r"(?<!\d)" + re.escape(sys.argv[1]) + r"(?!\d)")
    print(f"\nwhole-word '{sys.argv[1]}' found in:")
    n = 0
    for c in chunks:
        if c.get("source") in ("ois", "lms", "mail") and rx.search(c["text"]):
            n += 1
            print(f"  [{c['source']}] {c['title'][:60]} :: ...{c['text'][max(0,rx.search(c['text']).start()-60):rx.search(c['text']).end()+40]!r}")
            if n >= 15: break
    if not n: print("  nowhere -> that page was never captured")