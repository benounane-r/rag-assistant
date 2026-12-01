from sentence_transformers import SentenceTransformer
from src.index import load_index, search, MODEL_NAME
from src.generate import chat, SYSTEM, build_prompt
from src.config import TOP_K
import json, time
from datetime import datetime
from pathlib import Path
from src.mailsearch import mail_search

LOG = Path("logs/queries.jsonl")

REWRITE = ("Rewrite the user's last message as one standalone question that "
           "makes sense without the conversation. Keep the same language. "
           "Output only the question.")

class Assistant:
    def __init__(self, max_turns=4):
        self.index, self.chunks = load_index()
        self.model = SentenceTransformer(MODEL_NAME)
        self.history = []              # list of (question, answer)
        self.max_turns = max_turns

    def _standalone(self, question):
        if not self.history:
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
        hits = (mail_search(standalone, self.index, self.chunks, self.model, TOP_K)
        or search(standalone, self.index, self.chunks, self.model, top_k=TOP_K))
        messages = [{"role": "system", "content": SYSTEM}]
        for q, a in self.history[-self.max_turns:]:
            messages += [{"role": "user", "content": q},
                         {"role": "assistant", "content": a}]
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