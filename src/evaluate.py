from src.mailsearch import retrieve


def evaluate(eval_set, index, chunks, model, k=5):
    ks = [1, 3, 5]
    hits = {kk: 0 for kk in ks}
    rr_total = 0.0
    for item in eval_set:
        exp = item["expected"]
        exp = exp if isinstance(exp, list) else [exp]
        results = retrieve(item["question"], index, chunks, model, max(ks))
        rank_found = None
        for rank, (score, c) in enumerate(results, 1):
            if any(e.lower() in c["title"].lower() for e in exp):
                rank_found = rank
                break
        if rank_found:
            rr_total += 1 / rank_found
            for kk in ks:
                if rank_found <= kk:
                    hits[kk] += 1
    n = len(eval_set)
    out = {f"hit_at_{kk}": hits[kk] / n for kk in ks}
    out["mrr"] = rr_total / n
    return out