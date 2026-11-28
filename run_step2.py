from src.loaders.files import load_folder

docs = load_folder("data/raw/lms")
print(len(docs), "documents")
for d in docs[:10]:
    print(d.id, "|", d.course, "|", len(d.text), "chars")