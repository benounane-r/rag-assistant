import json
import re
import time
from datetime import datetime
from pathlib import Path

from sentence_transformers import SentenceTransformer

from src.config import TOP_K
from src.fusion import answer_fid
from src.generate import SYSTEM, build_prompt, chat
from src.index import MODEL_NAME, load_index
from src.mailsearch import retrieve

LOG = Path("logs/queries.jsonl")

REWRITE = ("Rewrite the user's last message as one standalone question that "
           "makes sense without the conversation. Keep the same language. "
           "Output only the question.")

# Only rewrite a message when it clearly leans on the earlier conversation.
FOLLOWUP = re.compile(
    r"\b(it|its|that|this|those|these|they|them|he|him|his|she|her|there|same|"
    r"above|previous|earlier|another|again|more)\b|^\s*(and|also|what about|how about|so)\b",
    re.I)
# Questions that stand on their own, whatever was said before.
INDEPENDENT = re.compile(
    r"what'?s new|\b(latest|newest|last|recent)\b.*\b(e-?mails?|mails?|messages?|announcements?)\b",
    re.I)


def needs_rewrite(question):
    if INDEPENDENT.search(question):
        return False
    return bool(FOLLOWUP.search(question)) or len(question.split()) <= 3


class Assistant:
    def __init__(self, max_turns=4, mode="fie"):
        self.index, self.chunks = load_index()
        self.model = SentenceTransformer(MODEL_NAME)
        self.history = []              # list of (question, answer)
        self.max_turns = max_turns
        self.mode = mode

    def _standalone(self, question):
        if not self.history or not needs_rewrite(question):
            return question
        convo = "\n".join(f"User: {q}\nAssistant: {a}"
                          for q, a in self.history[-self.max_turns:])
        msgs = [{"role": "system", "content": REWRITE},
                {"role": "user", "content":
                 f"Conversation:\n{convo}\n\nLast message: {question}\n\nStandalone question:"}]
        return chat(msgs, temperature=0).strip()

    def ask(self, question):
        t0 = time.time()
        standalone = self._standalone(question)
        hits = retrieve(standalone, self.index, self.chunks, self.model, TOP_K)
        messages = [{"role": "system", "content": SYSTEM}]
        for q, a in self.history[-self.max_turns:]:
            messages += [{"role": "user", "content": q},
                         {"role": "assistant", "content": a}]
        if self.mode == "fid":
            answer = answer_fid(question, hits, messages)
        else:
            messages.append({"role": "user", "content": build_prompt(question, hits)})
            answer = chat(messages)
        self.history.append((question, answer))
        self._log(question, standalone, hits, answer, time.time() - t0)
        return answer, hits, standalone

    def _log(self, question, standalone, hits, answer, seconds):
        LOG.parent.mkdir(exist_ok=True)
        rec = {
            "time": datetime.now().isoformat(timespec="seconds"),
            "question": question,
            "standalone": standalone,
            "top_score": round(hits[0][0], 3) if hits else None,
            "sources": [c["title"] for _, c in hits],
            "answer_chars": len(answer),
            "seconds": round(seconds, 1),
        }
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")