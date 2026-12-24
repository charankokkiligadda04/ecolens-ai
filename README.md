# EcoLens AI — Smart Waste Segregation & Recycling Assistant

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
- **Live AI Image & Text Classification:** Unseen photo upload/camera capture (`qwen/qwen3.8-27b` vision) and text description classification (`openai/gpt-oss-20b`), with retake prompts for blurry/unclear photos and safety warnings.
- **5-Language Localization (UI + AI Responses):** Default **English (`en`)**, plus full dynamic switching to **Telugu (`te`)**, **Hindi (`hi`)**, **Tamil (`ta`)**, and **Kannada (`kn`)** across navigation, modals, placeholders, guides, charts, and AI replies.
- **Strict Per-User Auth & Isolation:** Public browse-only experience for guests (5-bin & awareness cards, material guides). Private JWT-authenticated access for scans, history, insights, composting, reuse plans, household plans, posters, quizzes, and chat/voice sessions — every user's data is isolated in MongoDB Atlas.
- **Off-Topic Input Guards:** Politely redirects unrelated queries to waste/recycling/eco topics in the user's selected language.
- **RAG-Powered Eco-Tools (`50` curated chunks):** Material & E-Waste Reference Guides, Home Composting Guide, DIY Reuse/Upcycling Ideas, Household Waste Management Plan, AI Awareness Poster Studio (PNG download), and Adaptive Recycling Quiz.
- **Eco-Chatbot & Multilingual Voice Assistant:** RAG-grounded multi-turn chat linked to scan history, **Groq Whisper (`whisper-large-v3-turbo`)** speech-to-text, and browser `SpeechSynthesis` / `gTTS` MP3 read-aloud.
- **Clickable Info Modals & All-Device Responsive Design:** Interactive 5-bin and 3 awareness cards with detailed Do's/Don'ts, stats, and direct tool shortcuts; sticky responsive navigation works smoothly across mobile phones, tablets, split windows, and desktops.

## Tech Stack

- **Frontend:** React.js, Vite, Tailwind CSS, Recharts, Lucide Icons, `html-to-image` (deployed on **Vercel**)
- **Backend:** Python 3.12, FastAPI, Uvicorn, PyJWT / bcrypt (deployed on **Render**)
- **Database:** MongoDB Atlas (free M0 cluster, `waste_assistant` DB)
- **AI & Voice:** Groq Cloud API (`qwen/qwen3.8-27b`, `openai/gpt-oss-20b`, `whisper-large-v3-turbo`) + `gTTS`
- **RAG:** Markdown knowledge base (`docs/`, 50 chunks) with `sentence-transformers/all-MiniLM-L6-v2` + FAISS (local) and lightweight TF-IDF fallback (Render 512 MB free tier)
- **Observability:** Langfuse Cloud LLM tracing + Prometheus `/metrics` + Grafana 5-panel dashboard (`monitoring/`)
- **Testing & CI/CD:** `pytest` + `TestClient` (backend), `Vitest` + React Testing Library (frontend), GitHub auto-deploy to Vercel & Render

## Project Structure

```text
ecolens-ai/
├── docs/          # Curated RAG knowledge base (Markdown, 50 chunks)
├── backend/       # FastAPI backend (Render root directory)
├── frontend/      # React + Vite + Tailwind frontend (Vercel root directory)
└── monitoring/    # Prometheus & Grafana dashboard config
```

## Local Development

### Backend
```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Set GROQ_API_KEY (and optional MONGODB_URI, LANGFUSE keys, JWT_SECRET) in backend/.env
uvicorn main:app --reload
```

### Frontend
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Running Tests

```powershell
# Backend (13 tests: health, RAG, classification, safety, auth isolation, chat, voice, quiz)
cd backend
.venv\Scripts\pytest -v

# Frontend (6 tests: navigation, 5-language switch, auth modal, clickable modals, gated actions, chat drawer)
cd frontend
npm test
npm run build
```

## Monitoring (Prometheus + Grafana)

1. Point `monitoring/prometheus.yml` at your backend `/metrics` endpoint (local `127.0.0.1:8000` or live `ecolens-ai-vq66.onrender.com`).
2. Import `monitoring/grafana-dashboard.json` into Grafana to view the 5-panel dashboard (request rate, latency, error rate, active metrics, and LLM tracing).

## Environment Variables (Summary)

- **Backend (`backend/.env` / Render):** `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_VISION_MODEL`, `GROQ_WHISPER_MODEL`, `EMBEDDING_MODE` (`tfidf` on Render free tier), `MONGODB_URI`, `MONGODB_DB_NAME`, `FRONTEND_URL`, `JWT_SECRET`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`.
- **Frontend (Vercel):** `VITE_API_URL=https://ecolens-ai-vq66.onrender.com`.

> Never commit `.env` files or expose API keys/database passwords in public repositories.
