# Study Buddy: a Private Study Assistant (RAG)

A local, privacy-first assistant built with Retrieval-Augmented Generation (RAG). It answers questions about my own university data: course slides and LMS pages, university email, and student-system (OIS) records. It cites where each answer came from, remembers the conversation, and can plan grades. Everything runs on my laptop: no document or question leaves the machine.

Built for an MLOps course, so the project covers the full ML lifecycle: data loading, indexing, evaluation, experiment tracking, a regression gate, and query logging.

## How it works

```
 slides / LMS pages / Outlook mail / OIS pages
                     |
        loaders -> chunking -> embedding model -> FAISS index
                                                     |
 question -> (rewrite follow-up) -> source routing -> top-k retrieval
                                                     |
                  numbered contexts + chat history + question
                                                     |
                      local LLM (Ollama) -> answer + sources
```

This follows the standard RAG architecture:

1. **Query processing:** follow-up questions are rewritten into standalone ones using the conversation history.
2. **Embedding model:** the query is converted to a vector (multilingual sentence-transformers model).
3. **Vector database retrieval:** FAISS cosine-similarity search over document chunks.
4. **Retrieved contexts:** the top-k chunks are numbered and passed to the generator.
5. **LLM response generation:** a local model (Ollama) answers using only the retrieved context, in one of two modes:
   - **FiE-style:** all passages in a single prompt.
   - **FiD-style:** each passage is read separately and the extracts are then fused. This approximates Fusion-in-Decoder with a chat LLM; true FiD needs an encoder-decoder model.
6. **Response:** the answer is shown together with its sources and stored in conversation memory.

## Data sources

| Source | How it gets in |
|---|---|
| Slides and documents | PDF / PPTX / DOCX / TXT files in `data/raw/lms/<Course>/` |
| LMS pages | `python sync_web.py lms` (crawl, GET-only) or `python sync_web.py lmspage` (save pages by hand) |
| University mail | `python sync_outlook.py` (reads Outlook locally) |
| Student system (OIS) | `python sync_web.py ois` (log in yourself, press Enter to save a page) |

Sign-in is always done by hand in the browser. No passwords are stored or automated.

## Retrieval tailored to the data

- **Source routing:** "from OIS", "from LMS", and personal-record questions ("my grade", "my GPA") search only that source.
- **Mail-aware search:** sender names, "last / latest / what's new" sorting by date, sent vs received.
- **OIS grade chunks:** the grade table is split into one self-contained chunk per course, so a grade cannot be attached to the wrong course. Duplicate captures are removed.
- **Grade calculator:** questions like "what do I need to get 90 overall?" are answered by Python from the OIS numbers, not by the LLM, and say when a target is impossible.

## Stack

- Python 3.12
- sentence-transformers (`paraphrase-multilingual-MiniLM-L12-v2`) for embeddings
- FAISS for vector search
- Ollama (`qwen2.5:3b`, optionally `qwen2.5:7b`) as the local LLM
- Streamlit chat UI
- MLflow for experiment tracking
- Playwright and pywin32 for syncing the web portals and Outlook
- pypdf, python-pptx, python-docx for reading documents

## Setup (Windows)

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
ollama pull qwen2.5:3b
```

## Usage

```
python sync_outlook.py       # optional: pull mail
python sync_web.py lms       # optional: pull LMS course files
python sync_web.py ois       # optional: save OIS pages
python build_index.py        # load everything, chunk, embed, build the FAISS index
streamlit run app.py         # chat UI
python run_step6.py          # or chat in the terminal
```

Restart the app after rebuilding the index.

## Evaluation and MLOps

- `eval/eval_set.json` holds hand-written questions, each labelled with the document that answers it.
- `python run_step5.py` compares configurations (embedding model, chunk size, overlap) and logs `hit_at_1`, `hit_at_3`, `hit_at_5` and `mrr` to MLflow. View them with `mlflow ui`.
- `python gate.py --set-baseline` stores the current scores. `python gate.py` re-evaluates the built index and **fails if any metric drops** more than the tolerance below the baseline.
- Every query is logged to `logs/queries.jsonl` (time, rewritten question, top score, sources, latency).

**Findings so far:** the multilingual embedding model beat an English-only baseline at top-1 retrieval, and smaller chunks (100 words, 20 overlap) did slightly better than 200/40. The eval set is small, so differences of one question are treated as noise.

**Bugs found by testing the assistant on real data (and fixed):**
- Mail search hijacked slide questions because address words matched sender names: now display names only, plus cue words.
- Unrelated questions were rewritten as follow-ups: rewriting is now gated.
- Grades were attached to the wrong course because a table was split across chunks: now one chunk per course.
- The small LLM invented a grade and mixed up an exam's weight with the grade: stricter prompt, source routing, and the calculator for grade maths.

## Project layout

```
src/
  schema.py          common document format shared by all sources
  loaders/files.py   PDF / PPTX / DOCX / TXT loader
  loaders/mail.py    Outlook / eml / mbox / jsonl loader
  loaders/ois.py     per-course grade chunks, de-duplication
  chunking.py        overlapping word-window chunks with metadata
  index.py           embeddings, FAISS build / load / search
  mailsearch.py      source routing and mail-aware retrieval
  generate.py        prompt building and Ollama calls
  fusion.py          FiD-style per-passage fusion
  assistant.py       conversation memory, query rewriting, logging
  grades.py          grade calculator
  evaluate.py        hit@k and MRR
  config.py          chunk size, overlap, top-k
eval/                eval set and gate baseline
app.py               Streamlit chat UI
build_index.py       build the index
sync_outlook.py      mail sync
sync_web.py          LMS / OIS sync
sources.py           what is in the index?
run_step5.py         retrieval experiments (MLflow)
gate.py              regression gate
```

## Privacy

Documents, mail, OIS pages, the index, logs and MLflow runs are all stored locally and excluded from git (`data/`, `logs/`, `mlruns/`, browser profiles). Course slides belong to the instructors and are not included in this repository.

## Known limitations

- A 3B local model can drift from the retrieved context, so answers should be checked against the cited sources. A 7B model helps.
- The evaluation set is small, so metric differences between close configurations are not statistically meaningful.
- The grade calculator assumes the listed grades are all graded parts so far and does not know pass rules.
- OIS and LMS pages are saved by hand, not synced automatically.

## Roadmap

- [x] Email loader (university mail, Outlook)
- [x] Chat UI (Streamlit)
- [x] Per-passage answer fusion (FiD-style) compared with single-prompt fusion (FiE-style)
- [x] Student information system (OIS) data
- [x] Source routing and grade calculator
- [x] LMS crawl and manual page capture
- [ ] Eval questions for mail and OIS in the regression gate
- [ ] Demo mode that hides private threads
- [ ] Fully automatic sync (scheduled refresh)
- [ ] True FiD with an encoder-decoder model (e.g. flan-t5)