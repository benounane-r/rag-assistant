"""Grade calculator: the numbers come from OIS, the maths is done in Python,
so the small LLM cannot get it wrong."""
import re

STOP = {"and", "the", "of", "in", "to", "a", "an", "for"}
COMP = re.compile(r"([^.:]+?), (\d+)% of the course grade: (\d+(?:\.\d+)?)")
INTENT = re.compile(
    r"\b(need|needs|required?|have to (get|score)|must (get|score)|should (get|score))\b"
    r"|\bcan i (still )?(get|reach|pass|achieve)\b|\bto (get|reach|achieve|finish with)\b.*\b\d{2,3}\b")
FOCUS = re.compile(r"\b(final|remaining|rest|overall|total|average|pass|grade|score|mark)\b")
TARGET = re.compile(r"(?<![\d.])(\d{2,3})(?![\d.])")
ROMAN = {"i", "ii", "iii", "iv", "v"}


def _tokens(s):
    return {t for t in re.findall(r"[a-z0-9]+", s.lower()) if t not in STOP}


class GradeCalc:
    def __init__(self, chunks):
        self.courses = []          # (code, name, [(label, weight, grade)], chunk)
        for c in chunks:
            if c.get("source") != "ois" or not c["title"].startswith("OIS grades - "):
                continue
            code, name = c["title"][len("OIS grades - "):].split(" ", 1)
            comps = [(l.strip().split(". ")[-1], int(w), float(g))
                     for l, w, g in COMP.findall(c["text"].split(name + ".", 1)[-1])]
            if comps:
                self.courses.append((code, name, comps, c))

    @classmethod
    def from_index(cls):
        from src.index import load_index
        res = load_index()
        chunks = next(x for x in (res if isinstance(res, tuple) else (res,)) if isinstance(x, list))
        return cls(chunks)

    def _find(self, q):
        qt = _tokens(q)
        scored = []
        for code, name, comps, chunk in self.courses:
            if code in q:
                return (code, name, comps, chunk)
            nt = _tokens(name)
            scored.append((len(nt & qt) / len(nt), code, name, comps, chunk))
        scored.sort(key=lambda x: -x[0])
        if not scored or scored[0][0] < 0.75:
            return None
        if len(scored) > 1 and scored[1][0] == scored[0][0]:
            return None          # ambiguous course name
        return scored[0][1:]

    def answer(self, question):
        """Return (text, [(score, chunk)]) or None if this is not a grade-planning question."""
        q = question.lower()
        if not (self.courses and INTENT.search(q) and (FOCUS.search(q) or TARGET.search(q))):
            return None
        found = self._find(q)
        if not found:
            return None
        code, name, comps, chunk = found
        earned = sum(w * g / 100 for _, w, g in comps)
        done = sum(w for _, w, _ in comps)
        left = 100 - done
        have = "; ".join(f"{l} {g:g}/100 ({w}%)" for l, w, g in comps)
        head = (f"{name} ({code}) - your OIS grades so far: {have}. "
                f"That is {earned:.2f} points out of {done} counted so far, "
                f"with {left}% of the course grade still to come.")
        if left <= 0:
            return head + " Nothing is left to earn.", [(1.0, chunk)]
        m = TARGET.search(q)
        targets = [int(m.group(1))] if m and 0 < int(m.group(1)) <= 100 else [50, 60, 70, 80, 90]
        lines = []
        for t in targets:
            need = (t - earned) / (left / 100)
            if need <= 0:
                lines.append(f"- {t} overall: already secured.")
            elif need > 100:
                lines.append(f"- {t} overall: NOT possible. Even 100/100 on the remaining {left}% "
                             f"gives {earned + left:.2f}.")
            else:
                lines.append(f"- {t} overall: you need {need:.1f}/100 on the remaining {left}%.")
        tail = ("\n\n(Assumes the grades listed above are all the graded parts so far and the "
                f"remaining {left}% is graded together. Check your syllabus for pass rules.)")
        return head + "\n\n" + "\n".join(lines) + tail, [(1.0, chunk)]