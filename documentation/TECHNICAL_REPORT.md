# EcoLens AI — Technical Report (Research, Engineering, and CI Repair)

Date: 2026-12-29
Branch: `main`
Base commit: `2b87ddd` (CI repair changes are uncommitted)

## 1. Scope

This report covers the research and engineering upgrade delivered in commit
`2b87ddd` and the focused CI repair made in this run. The upgrade fixed
verified security and reliability gaps, added evaluation evidence for the RAG
and computer-vision paths, expanded automated tests and CI, and corrected
documentation. The CI repair fixed a failing frontend test and an accessibility
gap in the guest Sign In button. Existing frontend design and working API
modules were kept.

Only checks run in this session are reported as verification results in
Sections 3 and 5. The earlier CV baseline was not retrained or re-evaluated in
this run, so it is referenced only by artifact path in Section 4.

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
| 8 | No measured CV baseline; evaluation included warm-up in latency | Earlier upgrade added a TACO-derived dataset builder, CPU YOLO11n baseline, warm-up in `ml.evaluate`, and a markdown report writer | `test_ml_metrics.py` (existing); CV baseline not rerun in this session |
| 9 | RAG benchmark questions contained title/section hints | Added `key_term_only` scenario without hints alongside `full_question` | Section 3 measured run |
| 10 | Missing tests for several required areas | Added 22 backend tests covering auth hardening, proxy/limits, DB failure, classification rules, extended isolation, and RAG provenance | Backend suite 60 passed |
| 11 | CI run #3 failed in `AccountMenu.test.jsx`: login stored in `localStorage` leaked from the first test into the next test on Node 20, so the second test started logged in and showed "Open account menu" with no "Sign In" button. Also, the guest Sign In button had no accessible name on narrow screens because its text label is hidden below the `sm` breakpoint | Test clears `localStorage` in `beforeEach` (guarded when storage is absent) and clicks the unique "Sign In" button. Guest Sign In button now has `type="button"` and `aria-label={t.signIn}`; no fake or hidden duplicate button was added | Frontend suite 11 passed on Node 26.5.0 and Node 20.19.0 |

## 3. RAG evaluation (measured in this run)

Command:
`cd backend && EMBEDDING_MODE=tfidf MONGODB_URI="" GROQ_API_KEY="" python eval/evaluate_rag.py`

Result: exit 0. Report generated at 2026-12-29T10:40:59Z in
`reports/rag_eval_report.json` and `reports/rag_eval_report.md`.
Mode: `tfidf` (BM25 + TF-IDF; 52 chunks; 308 verified QA pairs; one Windows
laptop).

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
| Latency mean (ms) | 1.135 | 0.382 |
| Latency p95 (ms) | 1.634 | 0.754 |

Interpretation: the retriever finds the answer-bearing chunk first in 95.1% of
full questions, but only 60.7% when title and section hints are removed. This
shows a real dependency on question hints. Answer faithfulness is a lexical
token-overlap proxy, not an LLM-judge score. Dense FAISS retrieval was not
measured because `faiss` and `sentence-transformers` are not installed.

## 4. Computer vision baseline (not rerun in this session)

The earlier CV baseline was not retrained or re-evaluated during this CI
repair. Its stored artifacts remain in `reports/cv_baseline_report.md`,
`reports/cv_baseline_eval.json`, and `reports/cv_dataset_manifest.json`. Those
numbers are not presented as verification evidence for this run. The earlier
baseline used a small TACO subset (97 images) and CPU training, so it remains a
weak baseline, not a production accuracy claim for the live Roboflow + VLM
pipeline.

## 5. Verification in this run

| Check | Command | Result |
| :--- | :--- | :--- |
| Backend tests | `cd backend && python -m pytest -q` | 60 passed in 13.24s, exit 0 |
| Frontend tests (local Node 26.5.0) | `cd frontend && npm test -- --reporter=verbose` | 11 passed across 3 files, exit 0 |
| Frontend tests (CI Node 20.19.0) | `cd frontend && /tmp/node20test/node-v20.19.0-win-x64/node.exe node_modules/vitest/vitest.mjs run --reporter=verbose` | 11 passed across 3 files, exit 0 |
| Frontend production build | `cd frontend && npm run build` | passed with Vite 6.4.6, 2027 modules transformed, exit 0 |
| Frontend production build (Node 20.19.0) | `cd frontend && /tmp/node20test/node-v20.19.0-win-x64/node.exe node_modules/vite/bin/vite.js build` | passed, exit 0 |
| Environment validation | `python backend/scripts/validate_env.py` | exit 0, `problems: []` |
| RAG dataset check | `cd backend && python -c "import json; d=json.load(open('eval/qa_dataset.json',encoding='utf-8')); assert d['total_pairs']>=200 and d['verified_pairs']==d['total_pairs']; print(d['total_pairs'],'pairs verified')"` | 308 pairs verified, exit 0 |
| RAG evaluation | `cd backend && EMBEDDING_MODE=tfidf MONGODB_URI="" GROQ_API_KEY="" python eval/evaluate_rag.py` | exit 0, metrics in Section 3 |

The test logs also contain React `act(...)` warnings and a jsdom
`window.scrollTo` not-implemented warning. These warnings did not fail any
test.

## 6. CI

`.github/workflows/ci.yml` runs on push to `GRAMS`/`main` and on pull requests.
No workflow file was changed in this repair.
- Backend: installs `requirements-render.txt` + `pytest` (includes `redis`),
  runs pytest, validates env config, checks the 308 verified QA pairs, and runs
  the RAG evaluator. These steps passed locally in this run.
- Frontend: `npm ci`, `npm test`, `npm run build`. GitHub Actions run #3 failed
  here due to the `AccountMenu.test.jsx` storage leak described in Section 2.
  The fixed frontend suite and build passed locally on Node 20.19.0 and Node
  26.5.0.
- No deploy job exists. Render and Vercel deploys are manual.

## 7. Remaining limitations and not verified here

- **CI result not observed on GitHub.** The fix was verified locally with the
  same Node major version as CI (20.19.0), but no push was made, so a new GitHub
  Actions run was not triggered or observed.
- **Redis path is tested with a fake client only.** No Redis server was
  available locally. Real Upstash/Render Redis was not tested.
- **Production deployment not updated.** The live backend at Render and the
  live frontend still run the previous code and build.
- **CV baseline was not reproduced in this run.** Its stored results come from
  an earlier small TACO subset (97 images, 68 training images, 8 CPU epochs).
  The baseline has many false positives and is not a live-pipeline benchmark.
- **TACO class mapping is approximate.** TACO has 60 litter categories with no
  direct EcoLens bins; mapping decisions are documented in
  `backend/ml/taco_dataset.py`.
- **RAG evaluation is extractive and lexical.** Faithfulness is token overlap,
  not an LLM judge. Dense retrieval was not evaluated.
- **Live AI endpoints** were not called in tests; LLM and Roboflow calls are
  mocked.
- **No production load test** was repeated after the changes; the existing load
  report in `reports/load_test_report.md` predates the security changes.
