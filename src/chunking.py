def chunk_doc(doc, size=200, overlap=40):
    words = doc.text.split()
    chunks = []
    step = size - overlap
    for i, start in enumerate(range(0, len(words), step)):
        piece = words[start:start + size]
        if len(piece) < 30 and chunks:
            break
        chunks.append({
            "chunk_id": f"{doc.id}#{i}",
            "doc_id": doc.id,
            "source": doc.source,
            "title": doc.title,
            "course": doc.course,
            "date": doc.date,
            "text": " ".join(piece),
        })
    return chunks