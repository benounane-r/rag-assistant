"""FiD-style generation for a local LLM.

True Fusion-in-Decoder encodes every passage separately and fuses them inside
the decoder's cross-attention. A chat LLM can't be opened up like that, so this
approximates the idea: read each passage on its own (map), then fuse the
extracted notes in one final generation (reduce)."""
from src.generate import chat

MAP_SYSTEM = (
    "You extract evidence. From the passage, copy or briefly restate only the "
    "facts that help answer the question. If the passage has nothing relevant, "
    "reply exactly: NONE. Do not add anything that is not in the passage."
)


def answer_fid(question, hits, prefix):
    notes = []
    for i, (score, c) in enumerate(hits, 1):
        out = chat(
            [{"role": "system", "content": MAP_SYSTEM},
             {"role": "user", "content": f"Question: {question}\n\nPassage:\n{c['text']}"}],
            temperature=0, max_tokens=200,
        ).strip()
        if out and out.upper().strip(". ") != "NONE":
            notes.append(f"[{i}] ({c['title']}) {out}")
    context = "\n\n".join(notes) if notes else "(no relevant facts were found)"
    final = list(prefix) + [{
        "role": "user",
        "content": f"Context (facts extracted from numbered passages):\n"
                   f"{context}\n\nQuestion: {question}\nAnswer:",
    }]
    return chat(final)