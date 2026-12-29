# EcoLens AI — Smart Waste Segregation & Recycling Assistant

[![Live App](https://img.shields.io/badge/Live%20App-Vercel-16a34a?style=for-the-badge&logo=vercel&logoColor=white)](https://ecolensai-coral.vercel.app)
[![Backend API](https://img.shields.io/badge/Backend%20API-Render-0ea5e9?style=for-the-badge&logo=render&logoColor=white)](https://ecolens-ai-backend.onrender.com/health)

> **Try the Live Website:** https://ecolensai-coral.vercel.app

AI-powered waste segregation and recycling assistant combining **Computer Vision**, **RAG**, **Groq Cloud LLMs**, **MongoDB Atlas**, and a **5-language Eco-Chatbot with Voice Assistance**. Optional integrations: Roboflow Serverless segmentation, local YOLO models, Redis rate limiting, SMTP password-reset mail, and Langfuse tracing.

## Live Deployment

| Service | URL |
| :--- | :--- |
| **Live Web App (Vercel)** | https://ecolensai-coral.vercel.app |
| **Backend API (Render)** | https://ecolens-ai-backend.onrender.com |
| **Interactive Swagger Docs** | https://ecolens-ai-backend.onrender.com/docs |
| **Health Check** | https://ecolens-ai-backend.onrender.com/health |
| **Readiness Check** | https://ecolens-ai-backend.onrender.com/health/ready |
| **Prometheus Metrics** | https://ecolens-ai-backend.onrender.com/metrics |

> **Note:** On Render's free tier, the backend may sleep after ~15 minutes of inactivity and take ~30–50 seconds to wake on the first request. Render does **not** auto-deploy this repository; deploy backend changes manually from the Render dashboard or API.

## Key Features

- **5 Standardized Waste Categories:** `Biodegradable` (Green), `Recyclable` (Blue), `Hazardous` (Red), `Electronic` (Orange/E-Waste), and `Residual` (Grey).
- **Hybrid Vision Pipeline:** Optional Roboflow Serverless TACO instance segmentation and optional local YOLO detection/segmentation fused with a vision-language model (`GROQ_VISION_MODEL`, default `qwen/qwen3.8-27b`) for pixel-grounded item detection and relabeling. Includes image quality checks (blur, low light, resolution, corrupt files), IoU duplicate suppression, confidence calibration hooks, uncertainty flags, and deterministic safety/bin overrides.
- **Segregation Board:** Category-grouped board (Plastic, Organic, Metal, Paper, Glass, E-Waste, Hazardous, Other) with clickable mask-to-card highlighting and PNG export.
- **5-Language Localization (UI + AI Responses):** English (`en`), Telugu (`te`), Hindi (`hi`), Tamil (`ta`), and Kannada (`kn`) across UI, guides, warnings, and AI replies.
- **Strict Per-User Auth & Isolation:** Public read-only access to guides. Private Bearer-JWT access for scans, history, insights, composting, reuse ideas, household plans, posters, quizzes, and chat/voice sessions. Every private record is partitioned by the authenticated user ID.
- **RAG-Powered Eco-Tools (52 curated chunks):** Material & e-waste guides, home composting, DIY reuse, household waste plan, awareness poster, and quiz. Answers include source provenance (chunk ID, source URL, organization, verification flag).
- **Eco-Chatbot & Multilingual Voice:** RAG-grounded multi-turn chat linked to scan history, Groq Whisper speech-to-text, and browser `SpeechSynthesis` / `gTTS` MP3 playback.

## Tech Stack

- **Frontend:** React, Vite, Tailwind CSS, Recharts, Lucide Icons, `html-to-image` (deployed on Vercel)
- **Backend:** Python 3.12 / FastAPI / Uvicorn. Auth uses standard-library HMAC-SHA256 JWT (`iss`, `aud`, `iat`, `jti`, `tv`, `exp`) and PBKDF2-HMAC-SHA256 password hashing with 600,000 iterations and a `pbkdf2_sha256$600000$salt$hash` format (legacy hashes are upgraded on login).
- **Database:** MongoDB Atlas (free M0 cluster, `waste_assistant` database). If MongoDB is configured in production but unreachable, the API reports `503 DATABASE_UNAVAILABLE` instead of silently using an empty memory store.
- **AI, Vision & Voice:** Groq Cloud (`qwen/qwen3.8-27b` vision, `openai/gpt-oss-20b` text, `whisper-large-v3-turbo`) with optional failover to Google Gemini, Mistral, and OpenRouter. Roboflow and local YOLO are optional.
- **RAG:** Markdown knowledge base (`docs/`, 52 chunks with provenance frontmatter). Hybrid BM25 + TF-IDF retrieval with optional dense FAISS embeddings (`sentence-transformers/all-MiniLM-L6-v2` when installed and `EMBEDDING_MODE=local`; `EMBEDDING_MODE=tfidf` for the low-memory free tier).
- **Observability:** Langfuse Cloud tracing (optional) + Prometheus `/metrics` + Grafana dashboard JSON in `monitoring/`.
- **Testing & CI:** `pytest` + `TestClient` (backend), Vitest + React Testing Library (frontend). GitHub Actions runs backend tests, environment validation, RAG dataset verification, frontend tests, and the frontend build. Deployment is manual.

## Project Structure

```text
ecolens-ai/
├── docs/              # Curated RAG knowledge base (Markdown + provenance frontmatter)
├── documentation/     # Architecture, API, environment, research, dataset, training, evaluation, deployment, technical report
├── backend/           # FastAPI backend (Render root directory)
│   ├── app/           # Routers, services, security, config, logging
│   ├── ml/            # Dataset splits, TACO builder, YOLO training/eval, metrics, benchmark
│   ├── eval/          # Verified 308-pair RAG benchmark + evaluation script
│   ├── scripts/       # Load test, environment validation
│   └── tests/         # pytest suite (60 tests)
├── frontend/          # React + Vite + Tailwind frontend (Vercel root directory)
├── monitoring/        # Prometheus scrape config + Grafana 5-panel dashboard
├── reports/           # Measured RAG, CV, and load-test reports + dataset manifest
└── .github/workflows/ # CI: backend tests, frontend tests + build
```

## Database (MongoDB Atlas — `waste_assistant`)

All user accounts, scan results, chats, plans, posters, and quiz records are stored in MongoDB Atlas. Every private document carries `client_id = "user-" + <JWT sub>`. Indexes:

| Collection | Isolation key / Indexes | Purpose |
| :--- | :--- | :--- |
| `users` | unique `email` | Accounts (`name`, `email`, `password_hash`, `token_version`, `preferred_language`) |
| `password_resets` | unique `token_hash`, TTL `expires_at` | Hashed, single-use password reset tokens |
| `client_profiles` | unique `client_id` | User language preference and activity timestamps |
| `classifications` | `(client_id, created_at)`; `(client_id, primary_category, created_at)` | Image/text scan records (`items`, `primary_category`, `bin_label`, `rag_sources`, `ai_model`) |
| `chat_sessions` | `(client_id, updated_at)` | Multi-turn chat/voice sessions and messages |
| `household_plans` | `(client_id, created_at)` | Saved household waste plans |
| `posters` | `(client_id, created_at)` | Saved awareness poster records |
| `quiz_attempts` | `(client_id, created_at)` | Quiz scores, answers, timestamps |
| `quiz_cache` | TTL `created_at` (7 days) | Generated quiz bundles with answer keys |

## Monitoring & Observability (Prometheus + Grafana)

`/metrics` exposes HTTP request metrics plus LLM latency, token counts, LLM errors, RAG retrieval timing, and user gauges.

- `monitoring/prometheus.yml` scrapes the Render backend every 15 seconds (and an optional local target).
- `monitoring/grafana-dashboard.json` is a 5-panel Grafana dashboard that uses the same PromQL queries:

| Panel | PromQL Query |
| :--- | :--- |
| Requests per second | `sum(rate(http_requests_total[5m]))` |
| Server errors per second (5xx) | `sum(rate(http_requests_total{status=~"5.."}[5m])) or vector(0)` |
| LLM time, 95th percentile (s) | `histogram_quantile(0.95, sum by (le) (rate(llm_request_duration_seconds_bucket[5m])))` |
| Tokens per hour | `sum by (type) (increase(llm_tokens_total[1h])) or vector(0)` |
| LLM errors per hour | `sum by (status) (increase(llm_errors_total[1h])) or vector(0)` |

To run locally: start Prometheus with `prometheus --config.file=monitoring/prometheus.yml`, add Prometheus as a Grafana data source, and import `monitoring/grafana-dashboard.json`. Screenshots under `diagrams/` were taken before the latest deployment and are kept for history only.

## Environment Variables (Summary)

- **Backend (`backend/.env` or Render):** `APP_ENV`, `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_VISION_MODEL`, `GROQ_WHISPER_MODEL`, `GEMINI_API_KEY`, `MISTRAL_API_KEY`, `OPENROUTER_API_KEY`, `EMBEDDING_MODE` (`tfidf` on Render free tier), `ROBOFLOW_API_KEY`, `ROBOFLOW_MODEL_ID`, `MONGODB_URI`, `MONGODB_DB_NAME`, `FRONTEND_URL`, `JWT_SECRET`, `JWT_TTL_HOURS` (default 168), `TRUSTED_PROXY_HOPS` (0 locally, 1 on Render), `REDIS_URL` (optional shared rate limiting), `SMTP_*` / `PASSWORD_RESET_TTL_MINUTES` / `ALLOW_DEV_RESET_TOKEN`, `LANGFUSE_*`.
- **Frontend (Vercel):** `VITE_API_URL=https://ecolens-ai-backend.onrender.com`.

Full reference: [documentation/ENVIRONMENT.md](documentation/ENVIRONMENT.md).

## Research and Production Upgrades

- **Computer vision baseline:** reproducible TACO-derived 5-class subset builder (`backend/ml/taco_dataset.py`), YOLO11n baseline trained on CPU (`backend/ml/config.baseline.json`), and evaluation with precision, recall, F1, mAP@0.5, mAP@0.5:0.95, per-class AP, confusion matrix, and latency. See [reports/cv_baseline_report.md](reports/cv_baseline_report.md) and [documentation/TECHNICAL_REPORT.md](documentation/TECHNICAL_REPORT.md).
- **Research framework (`backend/ml/`):** annotation quality checks, leakage-free splitting with near-duplicate grouping, YOLO training/eval CLIs, detection metrics, and baseline-vs-candidate benchmarking.
- **RAG pipeline and benchmark:** 308 verified extractive QA pairs evaluated on the full question and on a hint-free key-term scenario. Measured Precision@K, Recall@K, MRR, Hit@1, answer faithfulness, and latency. See [documentation/EVALUATION.md](documentation/EVALUATION.md).
- **Backend security:** PBKDF2-HMAC-SHA256 600k iterations with legacy rehash on login, JWT `iss`/`aud`/`jti`/`tv` checks and revocation, 8-character password minimum, Redis-or-memory shared rate limiting keyed by verified user ID or trusted-proxy client IP, distributed login throttle, password-reset limits, hashed single-use reset tokens, upload signature checks, security headers, request IDs, structured logs, retries, circuit breakers, MongoDB reconnect, and explicit `503` when production MongoDB is unavailable.
- **Frontend:** error boundary, confidence/uncertainty notices, image quality notices, accessible navigation state, password-change token refresh, and 8-character password hints.
- **CI:** `.github/workflows/ci.yml` runs backend tests, env validation, RAG dataset check, frontend tests, and build.

### Documentation

- [Architecture](documentation/ARCHITECTURE.md)
- [API reference](documentation/API.md)
- [Environment variables](documentation/ENVIRONMENT.md)
- [Dataset preparation](documentation/DATASET.md)
- [Model training and evaluation](documentation/MODEL_TRAINING.md)
- [Research methodology](documentation/RESEARCH.md)
- [Evaluation reports](documentation/EVALUATION.md)
- [Deployment, monitoring and backup](documentation/DEPLOYMENT.md)
- [Technical report](documentation/TECHNICAL_REPORT.md)

### Reports

- [RAG evaluation report](reports/rag_eval_report.md)
- [CV baseline evaluation](reports/cv_baseline_report.md) and [dataset manifest](reports/cv_dataset_manifest.json)
- [Local load test report](reports/load_test_report.md)
