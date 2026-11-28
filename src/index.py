import json
from pathlib import Path
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
INDEX_DIR = Path("data/index")

def build_index(chunks):
    model = SentenceTransformer(MODEL_NAME)
    texts = [c["text"] for c in chunks]
    emb = model.encode(texts, batch_size=32, show_progress_bar=True,
                       normalize_embeddings=True)
    emb = np.asarray(emb, dtype="float32")
    index = faiss.IndexFlatIP(emb.shape[1])
    index.add(emb)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(INDEX_DIR / "faiss.index"))
    (INDEX_DIR / "chunks.json").write_text(
        json.dumps(chunks, ensure_ascii=False), encoding="utf-8")
    return index

def load_index():
    index = faiss.read_index(str(INDEX_DIR / "faiss.index"))
    chunks = json.loads((INDEX_DIR / "chunks.json").read_text(encoding="utf-8"))
    return index, chunks

def search(query, index, chunks, model, top_k=5):
    q = model.encode([query], normalize_embeddings=True).astype("float32")
    scores, ids = index.search(q, top_k)
    return [(float(s), chunks[i]) for s, i in zip(scores[0], ids[0]) if i != -1]

def build_memory_index(chunks, model_name):
    model = SentenceTransformer(model_name)
    emb = model.encode([c["text"] for c in chunks], batch_size=32,
                       normalize_embeddings=True)
    index = faiss.IndexFlatIP(emb.shape[1])
    index.add(np.asarray(emb, dtype="float32"))
    return index, model