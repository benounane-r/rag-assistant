import json
import re
import time

import mlflow
from sentence_transformers import SentenceTransformer

from src.config import TOP_K
from src.fusion import answer_fid
from src.generate import LLM_NAME, SYSTEM, build_prompt, chat
from src.index import MODEL_NAME, load_index, search

N_QUESTIONS = 10          # keep the run short; FiD makes TOP_K + 1 LLM calls per question

index, chunks = load_index()
model = SentenceTransformer(MODEL_NAME)
with open("eval/eval_set.json", encoding="utf-8") as f:
    questions = [item["question"] for item in json.load(f)][:N_QUESTIONS]

JUDGE = (
    "You are a strict grader. You get numbered context passages and an answer. "
    "Rate from 1 to 5 how well every claim in the answer is supported by the "
    "context (5 = fully supported, 1 = mostly unsupported or contradicts it). "
    "Reply with the number first, then one short sentence."
)


def fie(q, hits):          # all passages in ONE prompt (fusion at the encoder)
    return chat([{"role": "system", "content": SYSTEM},
                 {"role": "user", "content": build_prompt(q, hits)}])


def fid(q, hits):          # passages read separately, notes fused at the end
    return answer_fid(q, hits, [{"role": "system", "content": SYSTEM}])


def judge(q, hits, answer):
    ctx = "\n\n".join(f"[{i}] {c['text']}" for i, (s, c) in enumerate(hits, 1))
    out = chat([{"role": "system", "content": JUDGE},
                {"role": "user", "content": f"Context:\n{ctx}\n\nQuestion: {q}\n\nAnswer:\n{answer}"}],
               temperature=0, max_tokens=60)
    m = re.search(r"[1-5]", out)
    return int(m.group()) if m else None


mlflow.set_experiment("rag-generation")
for name, fn in [("fie", fie), ("fid", fid)]:
    secs, scores, lens = [], [], []
    for q in questions:
        hits = search(q, index, chunks, model, top_k=TOP_K)
        t0 = time.time()
        ans = fn(q, hits)
        secs.append(time.time() - t0)
        lens.append(len(ans))
        s = judge(q, hits, ans)
        if s:
            scores.append(s)
        print(f"  [{name}] {secs[-1]:5.1f}s  support={s}  {q[:50]}")
    metrics = {
        "avg_seconds": sum(secs) / len(secs),
        "avg_support_1to5": sum(scores) / max(len(scores), 1),
        "avg_answer_chars": sum(lens) / len(lens),
    }
    with mlflow.start_run(run_name=name):
        mlflow.log_params({"mode": name, "llm": LLM_NAME, "top_k": TOP_K,
                           "n_questions": len(questions)})
        mlflow.log_metrics(metrics)
    print(name.upper(), {k: round(v, 2) for k, v in metrics.items()})