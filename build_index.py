from src.loaders.files import load_folder
from src.chunking import chunk_doc
from src.index import build_index
from src.config import CHUNK_SIZE, OVERLAP

docs = load_folder("data/raw/lms")
chunks = [c for d in docs for c in chunk_doc(d, CHUNK_SIZE, OVERLAP)]
build_index(chunks)
print(len(docs), "docs ->", len(chunks), "chunks indexed")