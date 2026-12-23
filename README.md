# EcoLens AI — Waste Segregation & Recycling Assistant

AI-powered waste segregation and recycling assistant combining **Computer Vision**, **RAG (HuggingFace `all-MiniLM-L6-v2` + FAISS)**, **Groq Cloud LLMs**, **MongoDB Atlas**, **Langfuse**, **Prometheus + Grafana**, and a multilingual **Eco-Chatbot with Voice Assistance**.

## Project Structure

```text
waste-ai-assistant/
├── docs/          # Curated RAG knowledge base (Markdown)
├── backend/       # FastAPI backend (Render root directory)
├── frontend/      # React + Vite + Tailwind frontend (Vercel root directory)
└── monitoring/    # Local Prometheus & Grafana config
```

## Quick Start (Backend)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Fill GROQ_API_KEY (and optional MONGODB_URI, LANGFUSE keys) in backend/.env
uvicorn main:app --reload
```

Open `http://localhost:8000/docs` for interactive Swagger UI, `http://localhost:8000/health` for status, and `http://localhost:8000/metrics` for Prometheus metrics.

## Testing

```powershell
cd backend
.venv\Scripts\activate
pytest -v
```
