"""OIS pages: one clean chunk per course for the grade table, de-duplicated pages."""
import copy, hashlib, re

HEADER = re.compile(r"^.*?(\d{7,10})\s*-\s*(.+?)\s*$", re.M)          # "... 1400002063 - Cyber Security"
GRADE = re.compile(r"\(\s*%\s*(\d+)\s*\)\s*([^\n]+?)\s*\n+\s*(\d+(?:[.,]\d+)?)")
LABELS = {"ara sinavlar": "Midterm exam (Ara Sınavlar)", "quiz": "Quiz",
          "final": "Final exam", "proje": "Project", "ödev": "Homework"}


def _label(raw):
    key = raw.strip().lower().replace("ı", "i")
    return LABELS.get(key, raw.strip())


def _grade_blocks(text):
    """Split the grades page at every 'code - course name' header line that is
    followed by a grade table."""
    heads = [m for m in HEADER.finditer(text) if "Grade" in text[m.end():m.end() + 80]]
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        yield m.group(1), m.group(2), text[m.end():end]


def expand_ois(docs):
    out, seen = [], set()
    for d in docs:
        if d.source != "ois":
            out.append(d)
            continue
        blocks = list(_grade_blocks(d.text))
        new = []
        for code, name, body in blocks:
            parts = [f"{_label(l)}, {w}% of the course grade: {g.replace(',', '.')}"
                     for w, l, g in GRADE.findall(body)]
            if not parts:
                continue
            nd = copy.copy(d)
            nd.id = f"ois:grades:{code}"
            nd.title = f"OIS grades - {code} {name}"
            nd.text = (f"Your grades in OIS (student information system) for course "
                       f"{code} - {name}. " + ". ".join(parts) + ".")
            new.append(nd)
        for nd in (new or [d]):
            key = nd.id if new else hashlib.md5(nd.text.encode()).hexdigest()
            if key in seen:
                continue
            seen.add(key)
            out.append(nd)
    return out