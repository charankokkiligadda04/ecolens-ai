# EcoLens AI — Evaluation Reports

Reports are generated from real runs. Raw files:
- `reports/rag_eval_report.json` / `.md`
- `reports/cv_baseline_eval.json` / `reports/cv_baseline_report.md` / `reports/cv_dataset_manifest.json`
- `reports/load_test_report.json` / `.md`

## RAG retrieval (measured)

Command: `cd backend && python eval/evaluate_rag.py`
Environment: `EMBEDDING_MODE=tfidf` (lexical BM25 + TF-IDF; `faiss` and
`sentence-transformers` were not installed on the test machine). 52 chunks, 308
verified QA pairs. Latencies are per query on one Windows laptop.

### Scenario 1: full question (`full_question`)

| Metric | Value |
| :--- | ---: |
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
| Retrieval latency mean | 1.180 ms |
| Retrieval latency p95 | 1.808 ms |

### Scenario 2: key term only (`key_term_only`)

Query: `what is said about '<key_term>'` (document title and section name removed).

| Metric | Value |
| :--- | ---: |
| Precision@1 | 0.6071 |
| Precision@3 | 0.2846 |
| Precision@5 | 0.1890 |
| Recall@1 | 0.6071 |
| Recall@3 | 0.8539 |
| Recall@5 | 0.9448 |
| MRR | 0.7369 |
| Hit@1 | 0.6071 |
| Answer faithfulness (top-1 context) | 0.6868 |
| Answer faithfulness (top-5 context) | 0.9714 |
| Retrieval latency mean | 0.407 ms |
| Retrieval latency p95 | 0.975 ms |

How to read these numbers:
- Precision@K divides by K, but each question has one gold answer chunk, so the maximum Precision@3 is 1/3 and Precision@5 is 1/5. Use Hit@1 and MRR for ranking quality.
- The `full_question` scenario is easy because each generated question contains the document title and section name. The `key_term_only` scenario removes those hints. Hit@1 drops from 0.9513 to 0.6071, so the retriever depends partly on hints inside the question.
- Answer faithfulness is a lexical proxy: the share of gold answer tokens present in retrieved context. It shows grounding coverage, not LLM answer quality.
- Dense FAISS + BM25 hybrid mode is implemented but was not measured here because the embedding packages are not installed. No dense-vs-lexical improvement is claimed.
- The benchmark is extractive (generated from docs), not a human-paraphrased or open-ended answer-quality benchmark.

## Computer vision baseline (measured)

Dataset: TACO (Trash Annotations in Context, `https://github.com/pedropro/TACO`),
mapped to 5 EcoLens bins with `backend/ml/taco_dataset.py` (seed 42, max 40
images per class). 97 images downloaded and split with near-duplicate grouping:
68 train / 15 validation / 14 test images (leakage check passed). The mapping
puts food waste in `biodegradable`, clean rigid containers/dry paper in
`recyclable`, aerosols in `hazardous`, batteries in `electronic`, and
single-use/foam/soiled items in `residual`.

Model: `yolo11n.pt` (COCO-pretrained), detection task, 8 epochs, `imgsz=320`,
batch 16, seed 42, CPU (`Intel Core 5 210H`, torch 2.16.0+cpu, ultralytics
8.4.265). Trained with `python -m ml.train --data data/taco_baseline/split
--config ml/config.baseline.json --output-dir runs/ecolens`.

Evaluation: `python -m ml.evaluate --conf 0.25 --imgsz 320` on the 14 test
images (41 ground-truth boxes), warm latency.

| Metric | Value |
| :--- | ---: |
| Precision (IoU 0.5, conf 0.25) | 0.1157 |
| Recall | 0.3415 |
| F1 | 0.1728 |
| mAP@0.5 | 0.0589 |
| mAP@0.5:0.95 | 0.0462 |
| TP / FP / FN | 14 / 107 / 27 |
| Latency mean / median | 118.5 ms / 105.3 ms |
| Latency p95 / max | 162.3 ms / 293.1 ms |
| Model size | 5,462,106 bytes |

| Class | Test GT boxes | Precision | Recall | F1 | AP50 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| biodegradable | 2 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| recyclable | 19 | 0.1182 | 0.6842 | 0.2016 | 0.2789 |
| hazardous | 3 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| electronic | 1 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| residual | 16 | 0.0909 | 0.0625 | 0.0741 | 0.0156 |

Limits: this is a small CPU baseline with very few training images (68) and
very few test boxes for three classes (1–3 boxes). The scores show that a tiny
fine-tune is not production-ready; they are a reproducibility baseline, not a
claim about the production Roboflow/VLM pipeline. The predictions contain many
false positives (107) because 8 epochs on 68 images is not enough to separate
clutter from waste items. See `reports/cv_baseline_report.md`,
`reports/cv_dataset_manifest.json`, and `documentation/DATASET.md`.

## Frontend and backend automated tests

| Suite | Command | Result |
| :--- | :--- | :--- |
| Backend | `cd backend && python -m pytest -q` | 60 passed |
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

## Existing application benchmark

The earlier pipeline (Roboflow + VLM + RAG + Groq failover) was kept and
extended, not replaced. No accuracy or latency comparison between old and new
detection pipelines is claimed because no shared labelled test set was run for
the live Roboflow/VLM path.
