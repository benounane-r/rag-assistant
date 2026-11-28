import json, sys
from pathlib import Path
import mlflow
from sentence_transformers import SentenceTransformer
from src.index import load_index, MODEL_NAME
from src.evaluate import evaluate

BASELINE = Path("eval/baseline.json")
TOLERANCE = 0.07   # about one question in a 16-question set

index, chunks = load_index()
model = SentenceTransformer(MODEL_NAME)
eval_set = json.loads(Path("eval/eval_set.json").read_text(encoding="utf-8"))
metrics = evaluate(eval_set, index, chunks, model, k=5)
print("metrics:", metrics)

mlflow.set_experiment("rag-gate")
with mlflow.start_run():
    mlflow.log_metrics(metrics)
    mlflow.log_param("n_chunks", len(chunks))

if "--set-baseline" in sys.argv:
    BASELINE.write_text(json.dumps(metrics, indent=2))
    print("baseline saved")
    sys.exit(0)

if not BASELINE.exists():
    print("No baseline yet. Run: python gate.py --set-baseline")
    sys.exit(1)

base = json.loads(BASELINE.read_text())
failed = [k for k, v in base.items() if metrics.get(k, 0) < v - TOLERANCE]
if failed:
    print("GATE FAILED:", {k: (round(metrics[k], 3), base[k]) for k in failed})
    sys.exit(1)
print("GATE PASSED")