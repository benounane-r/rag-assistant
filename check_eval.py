import json
from src.loaders.files import load_folder
from src.chunking import chunk_doc
from src.index import build_memory_index, search

ML = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
with open("eval/eval_set.json", encoding="utf-8") as f:
    eval_set = json.load(f)
docs = load_folder("data/raw/lms")
chunks = [c for d in docs for c in chunk_doc(d)]
index, model = build_memory_index(chunks, ML)

for item in eval_set:
    res = search(item["question"], index, chunks, model, top_k=3)
    titles = [c["title"].split(" - ", 1)[-1][:28] for _, c in res]
    top1 = res[0][1]["title"].lower()
    ok = any(e.lower() in top1 for e in item["expected"])
    print("OK   " if ok else "CHECK", item["question"][:55], "|", titles)