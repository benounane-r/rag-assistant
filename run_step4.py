from sentence_transformers import SentenceTransformer
from src.index import load_index, search, MODEL_NAME
from src.generate import generate

index, chunks = load_index()
model = SentenceTransformer(MODEL_NAME)

while True:
    q = input("\nAsk (or press Enter to exit): ").strip()
    if not q:
        break
    hits = search(q, index, chunks, model, top_k=5)
    print("\n" + generate(q, hits))
    print("\nSources:")
    for i, (score, c) in enumerate(hits, 1):
        print(f"  [{i}] {score:.2f} {c['title']}")