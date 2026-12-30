# EcoLens AI — Environment Variables

Copy `backend/.env.example` to `backend/.env`. Never commit real keys.
Run `python backend/scripts/validate_env.py` to check the configuration.

## Core

| Variable | Default | Notes |
| :--- | :--- | :--- |
| `APP_ENV` | `development` | `production` turns config problems into blocking checks |
| `APP_NAME` | `EcoLens AI` | Shown in API metadata |
| `FRONTEND_URL` | `http://localhost:5173` | Comma-separated allowed CORS origins |
| `JWT_SECRET` | dev value | Must be a long random string in production |
| `JWT_TTL_HOURS` | `168` | Token lifetime in hours (1–720) |
| `TRUSTED_PROXY_HOPS` | `0` | Number of trusted reverse proxies. `0` ignores `X-Forwarded-For`; set `1` on Render |
| `MAX_IMAGE_MB` | `8` | Upload size limit |
| `MAX_AUDIO_MB` | `10` | Voice upload size limit |

## AI providers

| Variable | Required | Notes |
| :--- | :--- | :--- |
| `GROQ_API_KEY` | For live AI | Text, vision, Whisper |
| `GROQ_MODEL` | No | Default `openai/gpt-oss-20b` |
| `GROQ_VISION_MODEL` | No | Default `qwen/qwen3.8-27b` |
| `GROQ_WHISPER_MODEL` | No | Default `whisper-large-v3-turbo` |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | No | Free failover provider |
| `MISTRAL_API_KEY` / `MISTRAL_MODEL` | No | Free failover provider |
| `OPENROUTER_API_KEY` / `OPENROUTER_MODEL` | No | Free failover provider |
| `ROBOFLOW_API_KEY` / `ROBOFLOW_MODEL_ID` | No | Serverless segmentation |
| `YOLO_MODEL_PATH` | No | Local YOLO weights (needs `ultralytics`) |
| `YOLO_CONFIDENCE` | `0.25` | Local YOLO confidence threshold |
| `CONFIDENCE_TEMPERATURE` | `1.0` | Vision confidence calibration; fit on validation data |

## RAG

| Variable | Default | Notes |
| :--- | :--- | :--- |
| `EMBEDDING_MODE` | `local` | `local`, `hf_api`, or `tfidf` |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Dense embedding model |
| `HF_API_TOKEN` | empty | Needed for `hf_api` mode |
| `RAG_TOP_K` | `4` | Retrieved chunks per query |

## Data and observability

| Variable | Notes |
| :--- | :--- |
| `MONGODB_URI` | Leave empty for the local in-memory fallback. In production, if set and unreachable the API returns `503 DATABASE_UNAVAILABLE` instead of using memory |
| `MONGODB_DB_NAME` | Default `waste_assistant` |
| `LOG_LEVEL` / `LOG_FORMAT` | `LOG_FORMAT=json` for structured logs |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` | Optional tracing |

## Security and recovery

| Variable | Notes |
| :--- | :--- |
| `REDIS_URL` | Optional free Redis (e.g. Upstash) for shared AI/auth/reset rate limits and login throttle. Falls back to memory if unset or unreachable |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM` | Optional reset mail delivery |
| `PASSWORD_RESET_TTL_MINUTES` | Default `30` |
| `ALLOW_DEV_RESET_TOKEN` | Local tests only. Must be `false` in production |

## Frontend

| Variable | Notes |
| :--- | :--- |
| `VITE_API_URL` | Backend base URL. Set on Vercel to `https://ecolens-ai-backend.onrender.com` |
