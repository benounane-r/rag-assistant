from pathlib import Path
from pypdf import PdfReader
from pptx import Presentation
from docx import Document as DocxDocument
from src.schema import Doc

def read_pdf(p):
    return "\n".join((pg.extract_text() or "") for pg in PdfReader(p).pages)

def read_pptx(p):
    out = []
    for slide in Presentation(p).slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                out.append(shape.text_frame.text)
    return "\n".join(out)

def read_docx(p):
    return "\n".join(par.text for par in DocxDocument(p).paragraphs)

READERS = {
    ".pdf": read_pdf,
    ".pptx": read_pptx,
    ".docx": read_docx,
    ".txt": lambda p: Path(p).read_text(encoding="utf-8", errors="ignore"),
}

def load_folder(folder, source="lms"):
    docs = []
    for path in Path(folder).rglob("*"):
        reader = READERS.get(path.suffix.lower())
        if not reader:
            continue
        try:
            text = reader(path)
        except Exception as e:
            print(f"skip {path.name}: {e}")
            continue
        if not text.strip():
            print(f"empty (scanned?): {path.name}")
            continue
        docs.append(Doc(
            id=f"{source}:{path.relative_to(folder)}",
            source=source,
            title=path.stem,
            text=text,
            course=path.parent.name,
            meta={"path": str(path)},
        ))
    return docs