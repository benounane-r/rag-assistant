from sentence_transformers import SentenceTransformer
from src.loaders.files import load_folder
from src.chunking import chunk_doc
from src.index import build_index, search, MODEL_NAME

docs = load_folder("data/raw/lms")
chunks = [c for d in docs for c in chunk_doc(d)]
print(len(docs), "docs ->", len(chunks), "chunks")

index = build_index(chunks)
model = SentenceTransformer(MODEL_NAME)

for q in ["What is the difference between symmetric and asymmetric encryption?",
          "What is a firewall?"]:
    print("\nQ:", q)
    for score, c in search(q, index, chunks, model, top_k=3):
        print(f"  {score:.2f} | {c['title']} | {c['text'][:120]}...")