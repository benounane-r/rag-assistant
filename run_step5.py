import json
import mlflow
from src.loaders.files import load_folder
from src.chunking import chunk_doc
from src.index import build_memory_index
from src.evaluate import evaluate

with open("eval/eval_set.json", encoding="utf-8") as f:
    eval_set = json.load(f)
docs = load_folder("data/raw/lms")

ML = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CONFIGS = [
    {"model": ML, "size": 200, "overlap": 40},
    {"model": ML, "size": 100, "overlap": 20},
    {"model": "sentence-transformers/all-MiniLM-L6-v2", "size": 200, "overlap": 40},
]

mlflow.set_experiment("rag-retrieval")
for cfg in CONFIGS:
    chunks = [c for d in docs for c in chunk_doc(d, cfg["size"], cfg["overlap"])]
    index, model = build_memory_index(chunks, cfg["model"])
    with mlflow.start_run():
        mlflow.log_params({**cfg, "n_chunks": len(chunks), "k": 5})
        metrics = evaluate(eval_set, index, chunks, model, k=5)
        mlflow.log_metrics(metrics)
    print(cfg["model"].split("/")[-1], cfg["size"], metrics)