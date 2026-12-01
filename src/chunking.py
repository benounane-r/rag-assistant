def chunk_doc(doc, size=200, overlap=40):
    words = doc.text.split()
    prefix = ""
    if doc.source == "mail":
        to = (doc.meta.get("to") or "")[:120]
        prefix = f"[Email from {doc.author} to {to} on {(doc.date or '')[:10]}] "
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
            "author": doc.author,
            "to": doc.meta.get("to") if doc.meta else None,
            "text": prefix + " ".join(piece),
        })
    return chunks