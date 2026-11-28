# Private Study Assistant (RAG)

A local, privacy-first study assistant built with Retrieval-Augmented Generation (RAG). It answers questions about my own university material (course slides today, with email and student-system data planned), cites where each answer came from, and remembers the conversation. Everything runs on my laptop: no document or question leaves the machine.

Built for an MLOps course, so the project covers the full ML lifecycle: data loading, indexing, evaluation, experiment tracking, a regression gate, and query logging.

## How it works

```
 data/raw/...  ->  loaders  ->  chunking  ->  embedding model  ->  FAISS index
                                                                      |
 question -> (rewrite follow-up) -> embed query -> top-k retrieval <--+
                                                       |
                         retrieved contexts + chat history + question
                                                       |
                                       local LLM (Ollama) -> answer + sources
```

This follows the standard RAG architecture:

1. **Query processing:** follow-up questions are rewritten into standalone ones using the conversation history.
2. **Embedding model:** the query is converted to a vector (multilingual sentence-transformers model).
3. **Vector database retrieval:** FAISS cosine-similarity search over document chunks.
4. **Retrieved contexts:** the top-k chunks are numbered and passed to the generator.
5. **LLM response generation:** a local model (Ollama) answers using only the retrieved context.
6. **Response:** the answer is shown together with its sources and stored in conversation memory.

## Stack

- Python 3.12
- sentence-transformers (`paraphrase-multilingual-MiniLM-L12-v2`) for embeddings
- FAISS for vector search
- Ollama with `qwen2.5:3b` as the local LLM
- MLflow for experiment tracking
- pypdf, python-pptx, python-docx for reading course material

## Setup (Windows)

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
ollama pull qwen2.5:3b
```

Put course files in `data/raw/lms/<CourseName>/` (PDF, PPTX, DOCX or TXT). The `data/` folder is git-ignored.

## Usage

```
python build_index.py        # load files, chunk, embed, build the FAISS index
python run_step6.py          # chat with the assistant in the terminal
```

## Evaluation and MLOps

- `eval/eval_set.json` holds hand-written questions, each labelled with the lecture that answers it.
- `python run_step5.py` compares configurations (embedding model, chunk size, overlap) and logs `hit_at_1`, `hit_at_3`, `hit_at_5` and `mrr` to MLflow. View them with `mlflow ui`.
- `python gate.py --set-baseline` stores the current scores. `python gate.py` re-evaluates the built index and **fails if any metric drops** more than one question below the baseline.
- Every query is logged to `logs/queries.jsonl` (time, rewritten question, top score, sources, latency).

**Findings so far:** the multilingual embedding model beat an English-only baseline at top-1 retrieval, and smaller chunks (100 words, 20 overlap) did slightly better than 200/40. The eval set is small, so differences of one question are treated as noise.

## Project layout

```
src/
  schema.py        common document format shared by all data sources
  loaders/files.py PDF / PPTX / DOCX / TXT loader
  chunking.py      overlapping word-window chunks with metadata
  index.py         embeddings, FAISS build / load / search
  generate.py      prompt building and Ollama calls
  assistant.py     conversation memory, query rewriting, logging
  evaluate.py      hit@k and MRR
  config.py        chunk size, overlap, top-k
eval/              eval set and gate baseline
build_index.py     build the index
run_step5.py       retrieval experiments (MLflow)
run_step6.py       terminal chat
gate.py            regression gate
```

## Privacy

Documents, the index, logs and MLflow runs are all stored locally and excluded from git. Course slides belong to the instructors and are not included in this repository.

## Known limitations

- A 3B local model can drift from the retrieved context, so answers should be checked against the cited sources.
- The evaluation set is small, so metric differences between close configurations are not statistically meaningful.

## Roadmap

- [ ] Email loader (university mail)
- [ ] Chat UI (Streamlit)
- [ ] Per-passage answer fusion (FiD-style) compared with single-prompt fusion (FiE-style)
- [ ] Student information system (OIS) data
- [ ] Automatic sync from the LMS
- [ ] Demo mode that hides private threads