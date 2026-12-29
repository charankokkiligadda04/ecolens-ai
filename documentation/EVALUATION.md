# EcoLens AI — Evaluation Reports

Reports are regenerated from real runs. Raw files:
- `reports/rag_eval_report.json` / `.md`
- `reports/load_test_report.json` / `.md`

## RAG retrieval (measured)

Command: `cd backend && python eval/evaluate_rag.py`
Environment: `EMBEDDING_MODE=tfidf` (lexical BM25 + TF-IDF; `faiss` and
`sentence-transformers` were not installed on the test machine).

| Item | Value |
| :--- | ---: |
| Retrieval mode | `tfidf` (lexical BM25 + TF-IDF blended) |
| Chunks indexed | 52 |
| QA pairs evaluated | 308 (all answers verified against source docs) |
| Precision@1 | 0.9513 |
| Precision@3 | 0.3333 |
| Precision@5 | 0.2000 |
| Recall@1 | 0.9513 |
| Recall@3 | 1.0000 |
| Recall@5 | 1.0000 |
| MRR | 0.9756 |
| Hit@1 | 0.9513 |
| Answer faithfulness (top-1 context) | 0.9630 |
| Answer faithfulness (top-5 context) | 1.0000 |
| Retrieval latency mean | 2.810 ms |
| Retrieval latency p95 | 4.705 ms |

How to read these numbers:
- Precision@K divides by K, but each question has one gold answer chunk, so the maximum Precision@3 is 1/3 and Precision@5 is 1/5. Use Hit@1 and MRR for ranking quality.
- Answer faithfulness is a lexical proxy: the share of gold answer tokens present in retrieved context. It shows grounding coverage, not LLM answer quality.
- Dense FAISS + BM25 hybrid mode is implemented but was not measured here because the embedding packages are not installed. No dense-vs-lexical improvement is claimed.
- The benchmark is extractive (generated from docs with a key-term hint), not human-paraphrased.

## Frontend and backend automated tests

| Suite | Command | Result |
| :--- | :--- | :--- |
| Backend | `cd backend && python -m pytest -q` | 38 passed |
| Frontend | `cd frontend && npm test` | 11 passed |
| Frontend build | `cd frontend && npm run build` | passed |

## Controlled local load test (measured)

Command: `python backend/scripts/load_test.py --base-url http://127.0.0.1:8011 --concurrency 10 --requests 120`
Setup: local uvicorn on one Windows machine, in-memory database, AI keys disabled, 10 concurrent clients.

| Endpoint | OK / Total | RPS | Mean ms | Median ms | P95 ms | Max ms |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| GET /health | 120 / 120 | 63.88 | 83.86 | 82.58 | 125.56 | 163.76 |
| GET /api/guides | 120 / 120 | 90.42 | 104.42 | 101.56 | 153.42 | 175.86 |
| GET /api/guides/plastic | 120 / 120 | 90.62 | 104.77 | 104.71 | 123.21 | 131.54 |
| POST /api/visit | 120 / 120 | 118.05 | 79.51 | 80.84 | 103.78 | 174.99 |

Limits: these numbers cover four non-AI endpoints on one local machine. They do
not measure Render free-tier cold starts, MongoDB Atlas latency, or LLM calls.
No concurrency claim is made for production.

## Object detection benchmark

Not measured. No labelled waste image dataset, GPU, or `ultralytics` install was
available in this workspace. The code is implemented and unit-tested for metric
math and dataset splitting. Run `ml.evaluate` / `ml.benchmark` after supplying
data (see `documentation/MODEL_TRAINING.md`).

## Existing application benchmark

The earlier pipeline (Roboflow + VLM + RAG + Groq failover) was kept and
extended, not replaced. No accuracy or latency comparison between old and new
detection pipelines is claimed because no shared labelled test set was run.
