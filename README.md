# EcoLens AI — Smart Waste Segregation & Recycling Assistant

[![Live App](https://img.shields.io/badge/Live%20App-Vercel-16a34a?style=for-the-badge&logo=vercel&logoColor=white)](https://ecolens-ai-six.vercel.app)
[![Backend API](https://img.shields.io/badge/Backend%20API-Render-0ea5e9?style=for-the-badge&logo=render&logoColor=white)](https://ecolens-ai-vq66.onrender.com/health)
[![Prometheus Metrics](https://img.shields.io/badge/Metrics-Prometheus-e6522c?style=for-the-badge&logo=prometheus&logoColor=white)](https://ecolens-ai-vq66.onrender.com/metrics)

> **Try the Live Website:** https://ecolens-ai-six.vercel.app

AI-powered waste segregation and recycling assistant combining **Computer Vision**, **RAG**, **Groq Cloud LLMs**, **MongoDB Atlas**, **Langfuse Cloud Tracing**, **Prometheus + Grafana**, and a **5-Language Eco-Chatbot with Voice Assistance**.

## Live Deployment

| Service | URL |
| :--- | :--- |
| **Live Web App (Vercel)** | https://ecolens-ai-six.vercel.app |
| **Backend API (Render)** | https://ecolens-ai-vq66.onrender.com |
| **Interactive Swagger Docs** | https://ecolens-ai-vq66.onrender.com/docs |
| **Health Check** | https://ecolens-ai-vq66.onrender.com/health |
| **Prometheus Metrics** | https://ecolens-ai-vq66.onrender.com/metrics |

> **Note:** On Render's free tier, the backend may sleep after ~15 minutes of inactivity and take ~30–50 seconds to wake on the first request.

## Key Features

- **5 Standardized Waste Categories:** `Biodegradable` (Green), `Recyclable` (Blue), `Hazardous` (Red), `Electronic` (Orange/E-Waste), and `Residual` (Grey).
- **Live Hybrid AI Segmentation & Classification:** Combines **Roboflow Serverless TACO Instance Segmentation** (real pixel-exact translucent polygon masks + browser `<canvas>` white-background cutouts) with **Groq Vision (`qwen/qwen3.8-27b`)** pixel re-labeling, cross-material merge (so organic food scraps, paper, glass, and e-waste are never dropped), IoU duplicate suppression, and deterministic safety/bin overrides across all 5 languages.
- **Distinct Category-Grouped Segregation Board:** Color-coded board (`Plastic` Pink, `Organic` Green, `Metal` Blue, `Paper` Purple, `Glass` Orange, `E-Waste` Amber, `Hazardous` Red, `Other` Slate) with balanced card grids, color-coded numbered legend chips, clickable mask-to-card highlighting, and 1-click **Download PNG** export.
- **5-Language Localization (UI + AI Responses):** Default **English (`en`)**, plus full dynamic switching to **Telugu (`te`)**, **Hindi (`hi`)**, **Tamil (`ta`)**, and **Kannada (`kn`)** across navigation, modals, placeholders, guides, charts, safety warnings, and AI replies.
- **Proportional All-Device Responsive UI:** Adaptive panoramic background slideshow on mobile (no portrait zoom/crop) with full-bleed Ken Burns motion on desktop, sticky mobile 4-tab navigation, silky micro-animations, and `prefers-reduced-motion` support.
- **Strict Per-User Auth & Isolation:** Public browse-only experience for guests (5-bin & awareness cards, material guides). Private JWT-authenticated access for scans, history, insights, composting, reuse plans, household plans, posters, quizzes, and chat/voice sessions — every user's data is isolated in MongoDB Atlas.
- **Off-Topic Input Guards:** Politely redirects unrelated queries to waste/recycling/eco topics in the user's selected language.
- **RAG-Powered Eco-Tools (`50` curated chunks):** Material & E-Waste Reference Guides, Home Composting Guide, DIY Reuse/Upcycling Ideas, Household Waste Management Plan, AI Awareness Poster Studio (PNG download), and Adaptive Recycling Quiz.
- **Eco-Chatbot & Multilingual Voice Assistant:** RAG-grounded multi-turn chat linked to scan history, **Groq Whisper (`whisper-large-v3-turbo`)** speech-to-text, and browser `SpeechSynthesis` / `gTTS` MP3 read-aloud.
- **Clickable Info Modals & All-Device Responsive Design:** Interactive 5-bin and 3 awareness cards with detailed Do's/Don'ts, stats, and direct tool shortcuts; sticky responsive navigation works smoothly across mobile phones, tablets, split windows, and desktops.

## Tech Stack

- **Frontend:** React.js, Vite, Tailwind CSS, Recharts, Lucide Icons, `html-to-image` (deployed on **Vercel**)
- **Backend:** Python 3.12, FastAPI, Uvicorn, PyJWT / bcrypt (deployed on **Render**)
- **Database:** MongoDB Atlas (free M0 cluster, `waste_assistant` DB)
- **AI, Vision & Voice (`₹0` 4-Provider Failover):** Groq Cloud (`qwen/qwen3.8-27b`, `openai/gpt-oss-20b` → `120b`, `whisper-large-v3-turbo`) → **Google Gemini (`gemini-2.5-flash`)** → **Mistral (`pixtral-12b-2409`)** → **OpenRouter (`nemotron-nano-12b-v2-vl:free`)** + **Roboflow Serverless Segmentation** + thread-safe Singleflight TTL cache + `gTTS`
- **RAG:** Markdown knowledge base (`docs/`, 50 chunks) with `sentence-transformers/all-MiniLM-L6-v2` + FAISS (local) and lightweight TF-IDF fallback (Render 512 MB free tier)
- **Observability:** Langfuse Cloud LLM tracing + Prometheus `/metrics` + Grafana 5-panel dashboard (`monitoring/`)
- **Testing & CI/CD:** `pytest` + `TestClient` (backend), `Vitest` + React Testing Library (frontend), GitHub auto-deploy to Vercel & Render

## Project Structure

```text
ecolens-ai/
├── docs/              # Curated RAG knowledge base (Markdown + provenance frontmatter)
├── documentation/     # Architecture, API, environment, research, dataset, training, evaluation, deployment docs
├── backend/           # FastAPI backend (Render root directory)
│   ├── app/           # Routers, services, security, config, logging
│   ├── ml/            # Dataset splits, YOLO training/eval, detection metrics, benchmark
│   ├── eval/          # Verified 308-pair RAG benchmark + evaluation script
│   ├── scripts/       # Load test, environment validation
│   └── tests/         # pytest suite
├── frontend/          # React + Vite + Tailwind frontend (Vercel root directory)
├── reports/           # Measured evaluation and load-test reports
└── .github/workflows/ # CI: backend tests, frontend tests + build
```



## Database (MongoDB Atlas — `waste_assistant`)

EcoLens AI persists all user accounts, scan results, chats, plans, posters, and quiz records on **MongoDB Atlas (Free M0, AWS Mumbai `ap-south-1`)** with strict per-user isolation indexed by `(client_id, created_at)`:

| Collection | Live Docs | Indexes | Purpose |
| :--- | ---: | ---: | :--- |
| **`users`** | 4 | 2 | Registered accounts (`name`, unique `email`, bcrypt password hash) |
| **`client_profiles`** | 8 | 2 | User language preference & activity timestamps |
| **`classifications`** | 104 | 2 | Image & text scan results (`items`, `category`, `bin_label`, `polygon`, `rag_sources`, `ai_model`) |
| **`chat_sessions`** | 5 | 2 | Multi-turn Eco-Chat & Voice conversation history |
| **`household_plans`** | 1 | 2 | Saved personalized household waste plans |
| **`posters`** | 6 | 2 | Saved AI Awareness Poster Studio records |
| **`quiz_attempts`** | 2 | 2 | User quiz scores, answers & timestamps |
| **`quiz_cache`** | 3 | 1 | Cached generated quiz questions (saves LLM tokens) |

![MongoDB Atlas waste_assistant Collections](diagrams/mongodb-collections.png)

## Monitoring & Observability (Prometheus + Grafana)

EcoLens AI tracks real-time backend health, API traffic, error rates, and Groq LLM usage using **Prometheus** and **Grafana**:

- **Live Public Raw Metrics:** https://ecolens-ai-vq66.onrender.com/metrics

```text
EcoLens AI Backend (/metrics) ──▶ Prometheus (scrapes every 15s) ──▶ Grafana (5-panel dashboard)
      [Counts Metrics]                [Stores Time-Series]             [Visualizes Graphs]
```

### How It Works
- **FastAPI Backend (`/metrics`)** exposes lightweight counters and histograms for HTTP requests, Groq LLM latency, input/output token counts, and error totals.
- **Prometheus** (`monitoring/prometheus.yml`) scrapes `https://ecolens-ai-vq66.onrender.com/metrics` every **15 seconds**, verifies the backend is `UP`, and stores historical time-series data.
- **Grafana** (`monitoring/grafana-dashboard.json`) connects to Prometheus and visualizes those metrics on a **5-panel real-time dashboard**.

### 5-Panel Dashboard Metrics & Queries

| Panel | PromQL Query | Purpose |
| :--- | :--- | :--- |
| **Requests per second** | `sum(rate(http_requests_total[5m]))` | Live user & API traffic |
| **Server errors per second (5xx)** | `sum(rate(http_requests_total{status=~"5..|5xx"}[5m])) or vector(0)` | Backend crashes/errors (`0` = healthy) |
| **LLM time, 95th percentile (s)** | `histogram_quantile(0.95, sum by (le) (rate(llm_request_duration_seconds_bucket[5m])))` | Groq AI response speed |
| **Tokens per hour** | `sum by (type) (increase(llm_tokens_total[1h])) or vector(0)` | Input vs Output AI token consumption |
| **LLM errors per hour** | `sum by (status) (increase(llm_errors_total[1h])) or vector(0)` | Groq `429` rate-limit / failure count |

### Live Screenshots

**1. Prometheus Scrape Target (`ecolens-backend-render` — `1/1 UP`):**
*Confirms Prometheus is actively scraping live metrics from our Render backend every 15 seconds.*

![Prometheus Targets](diagrams/prometheus-targets.png)

**2. Prometheus Live Query (`llm_tokens_total`):**
*Real token consumption collected directly from Render (`51,444` input tokens & `16,362` output tokens, query loaded in `6ms`).*

![Prometheus Query llm_tokens_total](diagrams/prometheus-query.png)

**3. Grafana 5-Panel Live Dashboard:**
*All 5 real-time panels tracking live RPS (`~0.1`), server errors (`0`), LLM p95 latency (`~3.7s`), tokens/hour (`input` vs `output`), and LLM errors (`0`).*

![Grafana 5-Panel Live Dashboard](diagrams/grafana-dashboard.png)

### Run Monitoring Locally

> Note: Prometheus (`localhost:9090`) and Grafana (`localhost:3000`) run locally for monitoring; the raw backend metrics endpoint (`/metrics`) is publicly accessible 24/7 on Render.

1. Start Prometheus:
   ```powershell
   prometheus.exe --config.file=monitoring/prometheus.yml
   ```
   Confirm `ecolens-backend-render` shows **`UP`** under **Status → Target health** (`http://localhost:9090/targets`).
2. Start/open Grafana (`http://localhost:3000`), add Prometheus (`http://localhost:9090`) as a data source, and import `monitoring/grafana-dashboard.json`.
3. Send a scan or chat request on the live app — within **15 seconds**, live metrics and curves update automatically.

## Environment Variables (Summary)

- **Backend (`backend/.env` / Render):** `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_VISION_MODEL`, `GROQ_WHISPER_MODEL`, `GEMINI_API_KEY`, `MISTRAL_API_KEY`, `OPENROUTER_API_KEY`, `EMBEDDING_MODE` (`tfidf` on Render free tier), `ROBOFLOW_API_KEY`, `ROBOFLOW_MODEL_ID`, `MONGODB_URI`, `MONGODB_DB_NAME`, `FRONTEND_URL`, `JWT_SECRET`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`.
- **Frontend (Vercel):** `VITE_API_URL=https://ecolens-ai-vq66.onrender.com`.

## Research and Production Upgrades

This branch adds a research-grade evaluation and hardening layer while keeping the existing app and API compatible.

- **Computer vision:** optional local YOLO detection/segmentation fused with Roboflow, IoU duplicate suppression, polygon alignment, image quality validation (blur, low light, resolution, corrupt files), confidence calibration, uncertainty and unknown-item flags.
- **Research framework (`backend/ml/`):** annotation quality checks, leakage-free splitting with near-duplicate grouping, YOLO training/eval CLIs, precision/recall/F1, mAP@50, mAP@50-95, per-class metrics, confusion matrix, latency, model size, and baseline-vs-candidate benchmarking.
- **RAG (`backend/app/services/rag_service.py`):** provenance metadata, section+paragraph chunking with overlap, BM25 + TF-IDF/dense hybrid retrieval, Reciprocal Rank Fusion, reranking with MMR-lite diversity, multilingual query expansion, source URLs in replies.
- **RAG benchmark (`backend/eval/`):** 308 verified extractive QA pairs; measured Precision@K, Recall@K, MRR, Hit@1, answer faithfulness, and latency. See [documentation/EVALUATION.md](documentation/EVALUATION.md).
- **Backend security:** JWT token_version revocation, hashed single-use password reset tokens, password policy, constant-work login, Redis-or-memory rate limiting, upload signature checks, security headers, request IDs, structured logs, validation error shape, retries, circuit breakers, MongoDB reconnect + indexes.
- **Frontend:** error boundary, confidence level and low-confidence review prompt, image quality notices, accessible navigation state, password-change token refresh.
- **CI:** GitHub Actions runs backend tests, env validation, RAG benchmark check, frontend tests, and build.

### Documentation

- [Architecture](documentation/ARCHITECTURE.md)
- [API reference](documentation/API.md)
- [Environment variables](documentation/ENVIRONMENT.md)
- [Dataset preparation](documentation/DATASET.md)
- [Model training and evaluation](documentation/MODEL_TRAINING.md)
- [Research methodology](documentation/RESEARCH.md)
- [Evaluation reports](documentation/EVALUATION.md)
- [Deployment, monitoring and backup](documentation/DEPLOYMENT.md)

### Reports

- [RAG evaluation report](reports/rag_eval_report.md)
- [Local load test report](reports/load_test_report.md)
