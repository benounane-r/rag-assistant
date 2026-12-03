import sys
from src.loaders.files import load_folder
from src.loaders.mail import load_mail
from src.chunking import chunk_doc
from src.index import build_index
from src.config import CHUNK_SIZE, OVERLAP
from src.loaders.ois import expand_ois

SKIP = ("noreply", "no-reply", "donotreply", "newsletter", "marketing")

def keep(d):
    who = (d.author or "").lower()
    return "atlas.edu.tr" in who or not any(s in who for s in SKIP)

docs = load_folder("data/raw/lms") 
docs += load_folder("data/raw/ois", source="ois")
docs = expand_ois(docs)
if "--no-mail" not in sys.argv:
    docs += [d for d in load_mail("data/raw/mail") if keep(d)]

chunks = [c for d in docs for c in chunk_doc(d, CHUNK_SIZE, OVERLAP)]
build_index(chunks)
print(len(docs), "docs ->", len(chunks), "chunks indexed")