"""Show exactly which eval questions are not answered at rank 1, and what was
retrieved instead. Run it when python gate.py fails."""
import json

from sentence_transformers import SentenceTransformer

from src.index import MODEL_NAME, load_index
from src.mailsearch import retrieve

index, chunks = load_index()
model = SentenceTransformer(MODEL_NAME)
with open("eval/eval_set.json", encoding="utf-8") as f:
    items = json.load(f)

bad = 0
for it in items:
    exp = it["expected"] if isinstance(it["expected"], list) else [it["expected"]]
    hits = retrieve(it["question"], index, chunks, model, 5)
    rank = next((r for r, (s, c) in enumerate(hits, 1)
                 if any(e.lower() in c["title"].lower() for e in exp)), None)
    if rank != 1:
        bad += 1
        print(f"rank={rank}  {it['question'][:75]}")
        print("   expected:", exp)
        for s, c in hits[:3]:
            print(f"   got: {c['source']:4s} {s:.2f}  {c['title'][:60]}")
print(f"\n{len(items) - bad}/{len(items)} correct at rank 1")