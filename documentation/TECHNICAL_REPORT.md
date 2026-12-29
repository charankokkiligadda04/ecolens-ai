# EcoLens AI — Technical Report (Research and Engineering Gap-Closing Upgrade)

Date: 2026-12-29
Branch: `GRAMS`
Base commit for this upgrade: `98280df` (uncommitted work on top of it)

## 1. Scope

This upgrade audited the existing implementation, fixed verified security and
reliability gaps, added evaluation evidence for the RAG and computer-vision
paths, expanded automated tests and CI, and corrected documentation. Existing
frontend design and working API modules were kept.

## 2. Audit findings and implemented fixes

| # | Verified issue | Fix | Test coverage |
| :--- | :--- | :--- | :--- |
| 1 | AI rate limiter keyed on the raw `Authorization` header, so re-login or token change gave a fresh bucket | Key on verified JWT `sub` (`user:<id>`); invalid or missing tokens use the client IP bucket | `test_ai_rate_limit_keys_by_verified_user_and_ignores_spoofed_client_id` |
| 2 | Rate limiting trusted `X-Forwarded-For` first entry, easy to spoof | `client_ip_from_request` uses `request.client.host`; reads `X-Forwarded-For` only from the right by `TRUSTED_PROXY_HOPS` (default 0; Render 1); rejects invalid IPs | `test_trusted_proxy_hops_control_forwarded_for` |
| 3 | Login throttle and password-reset limiter were memory-only, and `/reset-password` had no endpoint limit | `DistributedLoginThrottle` and distributed sliding-window limiters on Redis when `REDIS_URL` is set, in-memory fallback with fail-safe behavior when Redis fails; auth endpoints limited per IP, forgot-password limited per account hash and per IP | `test_redis_limiter_enforces_shared_limit_and_falls_back_on_failure`, `test_distributed_login_throttle_memory_and_redis_paths`, `test_forgot_password_rate_limit_per_account` |
| 4 | PBKDF2 used 120,000 iterations; minimum password length was 6 | 600,000 iterations with `pbkdf2_sha256$600000$salt$hash` format; legacy hashes still verify and upgrade on login without revoking sessions; minimum password length 8 (backend + frontend in 5 languages) | `test_password_hash_format_and_legacy_upgrade_on_login`, `test_minimum_password_length_is_eight` |
| 5 | JWT had no issuer/audience claims and fixed TTL | HS256 JWT now requires `iss=ecolens-ai`, `aud=ecolens-ai-web`, `iat`, `jti`, `exp`, and `tv`; expired, wrong-secret, wrong-alg, missing-claim and tampered tokens are rejected; `JWT_TTL_HOURS` configurable | `test_jwt_claims_and_tamper_rejection` |
| 6 | Production MongoDB connection failure silently fell back to an empty memory store | `DatabaseUnavailableError`, `mode="unavailable"` in production when configured Mongo fails, guards on repository methods, JSON `503 DATABASE_UNAVAILABLE` handler, `/health/ready` reports `db: false` | `test_production_mongo_failure_marks_db_unavailable`, `test_development_mongo_failure_falls_back_to_memory`, `test_api_returns_503_when_database_unavailable`, `test_classification_returns_503_during_database_outage` |
| 7 | README listed stale deployment URLs, wrong auth stack, wrong chunk count, missing `monitoring/` files, and claimed automatic deploy | README and docs updated to live URLs (`ecolensai-coral.vercel.app`, `ecolens-ai-backend.onrender.com`), actual stack, 52 chunks, manual deploy, accurate DB table; `monitoring/prometheus.yml` and Grafana dashboard JSON added | Documentation review |
| 8 | No measured CV baseline; evaluation included warm-up in latency | TACO-derived dataset builder, CPU YOLO11n baseline trained and evaluated, warm-up added to `ml.evaluate`, markdown report writer added | `test_ml_metrics.py` (existing), measured run in Section 4 |
| 9 | RAG benchmark questions contained title/section hints | Added `key_term_only` scenario without hints alongside `full_question` | `eval/evaluate_rag.py` measured run in Section 3 |
| 10 | Missing tests for several required areas | Added 22 backend tests covering auth hardening, proxy/limits, DB failure, classification rules, extended isolation, and RAG provenance | Backend suite 60 passed |

## 3. RAG evaluation (actual measured results)

Command: `cd backend && python eval/evaluate_rag.py`
Mode: `tfidf` (BM25 + TF-IDF; 52 chunks; 308 verified QA pairs; one Windows laptop).

| Metric | full_question | key_term_only |
| :--- | ---: | ---: |
| Precision@1 | 0.9513 | 0.6071 |
| Precision@3 | 0.3333 | 0.2846 |
| Precision@5 | 0.2000 | 0.1890 |
| Recall@1 | 0.9513 | 0.6071 |
| Recall@3 | 1.0000 | 0.8539 |
| Recall@5 | 1.0000 | 0.9448 |
| MRR | 0.9756 | 0.7369 |
| Hit@1 | 0.9513 | 0.6071 |
| Faithfulness (top-1 context) | 0.9630 | 0.6868 |
| Faithfulness (top-5 context) | 1.0000 | 0.9714 |
| Latency mean (ms) | 1.180 | 0.407 |
| Latency p95 (ms) | 1.808 | 0.975 |

Interpretation: the retriever finds the answer-bearing chunk first in 95.1% of
full questions, but only 60.7% when title and section hints are removed. This
shows a real dependency on question hints. Answer faithfulness is a lexical
token-overlap proxy, not an LLM-judge score. Dense FAISS retrieval was not
measured because `faiss` and `sentence-transformers` are not installed.

## 4. Computer vision baseline (actual measured results)

Dataset: TACO subset built by `backend/ml/taco_dataset.py` with seed 42.
97 images downloaded, split 68 train / 15 validation / 14 test, leakage check
passed, 5 EcoLens classes mapped from TACO categories. Dataset manifest:
`reports/cv_dataset_manifest.json`.

Model: `yolo11n.pt`, detection, 8 epochs, `imgsz=320`, batch 16, CPU.
Trained with `python -m ml.train --data data/taco_baseline/split --config
ml/config.baseline.json --output-dir runs/ecolens`. Evaluated at conf 0.25 on
the 14 test images (41 ground-truth boxes), warm latency.

| Metric | Value |
| :--- | ---: |
| Precision | 0.1157 |
| Recall | 0.3415 |
| F1 | 0.1728 |
| mAP@0.5 | 0.0589 |
| mAP@0.5:0.95 | 0.0462 |
| TP / FP / FN | 14 / 107 / 27 |
| Latency mean / median | 118.5 ms / 105.3 ms |
| Latency p95 / max | 162.3 ms / 293.1 ms |
| Model size | 5,462,106 bytes |

Class-wise results:

| Class | GT boxes | Precision | Recall | F1 | AP50 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| biodegradable | 2 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| recyclable | 19 | 0.1182 | 0.6842 | 0.2016 | 0.2789 |
| hazardous | 3 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| electronic | 1 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| residual | 16 | 0.0909 | 0.0625 | 0.0741 | 0.0156 |

Interpretation: the baseline is weak and has many false positives. The training
set is very small (68 images), the model ran for 8 epochs on CPU, and three
classes have only 1–3 test boxes. `recyclable` is the only class with usable
recall (0.6842). These numbers are a reproducible baseline, not a production
accuracy claim for the live Roboflow + VLM pipeline.

## 5. Automated tests and build verification

| Check | Command | Result |
| :--- | :--- | :--- |
| Backend tests | `cd backend && python -m pytest -q` | 60 passed |
| Frontend tests | `cd frontend && npm test` | 11 passed |
| Frontend production build | `cd frontend && npm run build` | passed |
| Environment validation | `python backend/scripts/validate_env.py` | passed, `problems: []` |
| RAG dataset check | `qa_dataset.json` | 308 / 308 pairs verified |

New test files:
- `backend/tests/test_auth_hardening.py` (5 tests)
- `backend/tests/test_rate_limit_proxy.py` (5 tests)
- `backend/tests/test_db_failures.py` (5 tests)
- `backend/tests/test_classification_rules.py` (5 tests)
- `backend/tests/test_isolation_extended.py` (2 tests)

## 6. CI

`.github/workflows/ci.yml` runs on push to `GRAMS`/`main` and on pull requests:
- Backend: install `requirements-render.txt` + `pytest` (now includes `redis`), run pytest, validate env config, check the 308 verified QA pairs, run the RAG evaluator.
- Frontend: `npm ci`, `npm test`, `npm run build`.
- No deploy job exists. Render and Vercel deploys are manual.

## 7. Remaining limitations and not verified here

- **Redis path is tested with a fake client only.** No Redis server was available locally. Real Upstash/Render Redis was not tested.
- **Production deployment not updated.** The live backend at Render still runs the previous code until manually deployed. The live frontend still serves the previous build.
- **CV baseline is small and weak.** 97 images, 68 training images, 8 CPU epochs, three rare classes. A proper study needs a larger labelled test set, more epochs, and evaluation of the Roboflow + VLM pipeline on shared ground truth.
- **TACO class mapping is approximate.** TACO has 60 litter categories with no direct EcoLens bins; mapping decisions are documented in `backend/ml/taco_dataset.py`.
- **RAG evaluation is extractive and lexical.** Faithfulness is token overlap, not an LLM judge. Dense retrieval was not evaluated.
- **Live AI endpoints** were not called in tests; LLM and Roboflow calls are mocked.
- **No production load test** was repeated after the changes; the existing load report in `reports/load_test_report.md` predates this branch's security changes.
