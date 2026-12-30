# EcoLens AI — Deployment, Monitoring and Backup Guide

## Current free-tier deployment

| Service | URL |
| :--- | :--- |
| Frontend (Vercel) | https://ecolensai-coral.vercel.app |
| Backend (Render) | https://ecolens-ai-backend.onrender.com |
| Health | https://ecolens-ai-backend.onrender.com/health |
| Readiness | https://ecolens-ai-backend.onrender.com/health/ready |
| Metrics | https://ecolens-ai-backend.onrender.com/metrics |
| Swagger | https://ecolens-ai-backend.onrender.com/docs |

Vercel build env: `VITE_API_URL=https://ecolens-ai-backend.onrender.com`.

### Render backend

- Root directory: `backend`
- Build command: `pip install -r requirements-render.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- `runtime.txt`: `python-3.12.0`

Required Render environment variables:
`MONGODB_URI`, `MONGODB_DB_NAME`, `JWT_SECRET`, `FRONTEND_URL` (comma-separated origins),
`GROQ_API_KEY`, `EMBEDDING_MODE=tfidf`, `APP_ENV=production`, `TRUSTED_PROXY_HOPS=1`,
`ROBOFLOW_API_KEY` (optional), `LANGFUSE_*` (optional), `SMTP_*` (optional for password reset mail),
`REDIS_URL` (optional free Upstash Redis for shared rate limits and login throttling),
`JWT_TTL_HOURS` (optional, default 168).

Set `JWT_SECRET` to a long random value. Production startup logs a warning for weak config.
`TRUSTED_PROXY_HOPS=1` makes `X-Forwarded-For` handling safe behind Render's proxy; leave it `0` locally.
If MongoDB is unreachable in production, private endpoints return `503 DATABASE_UNAVAILABLE`
instead of an empty memory store, and `/health/ready` returns `503`.

### Deploying this branch (manual)

1. Render dashboard -> service -> **Manual Deploy** -> Deploy latest commit (or use the Render API/deploy hook).
2. Add `TRUSTED_PROXY_HOPS=1` and (optionally) `REDIS_URL` to the Render environment.
3. Check `GET /health` for `trusted_proxy_hops`, `login_throttle_backend`, and `rate_limiter_backend`.
4. Deploy the frontend with the command below, then check the password hint says **Minimum 8 characters**.

GitHub Actions does not deploy. The frontend URL currently serves commit `98280df`; backend changes from this branch are not live until you deploy them.

### Frontend deploy

```bash
cd frontend
npx vercel deploy --prod --yes --build-env VITE_API_URL=https://ecolens-ai-backend.onrender.com
```

### Local development

```bash
# Backend
cd backend
python -m venv .venv
.venv/Scripts/activate        # Windows, or: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000

# Frontend
cd frontend
npm install
npm run dev                   # http://127.0.0.1:5173
```

Create `backend/.env` from `backend/.env.example`. Leave `MONGODB_URI` empty to use the in-memory store.

## Health and monitoring

- `/health/live` for liveness probes.
- `/health/ready` returns `503` when RAG has no chunks or the DB is unreachable.
- `/health` reports provider configuration, YOLO status, rate limiter backend, and RAG mode.
- `/metrics` exposes Prometheus HTTP metrics plus LLM latency, tokens, errors, RAG retrieval timing, and user gauges.
- Request IDs: every response has `X-Request-ID`; access logs include method, path, status, duration.
- Set `LOG_FORMAT=json` to ship logs to a collector.
- Error tracking: backend logs unhandled errors with stack traces via `ecolens.access` / root logger. No external paid service is required. Connect any free log drain to Render if needed.

## Database backup guidance (MongoDB Atlas free tier)

1. Atlas free M0 does not include automatic backups. Run a scheduled dump from a machine with `mongodump`.
2. Example backup command (store the URI in an environment variable, never in git):

   ```bash
   mongodump --uri="$MONGODB_URI" --db=waste_assistant --archive=ecolens-$(date +%F).gz --gzip
   ```

3. Restore:

   ```bash
   mongorestore --uri="$MONGODB_URI" --db=waste_assistant --archive=ecolens-YYYY-MM-DD.gz --gzip
   ```

4. Keep at least 7 daily backups in encrypted storage outside the database host.
5. Test a restore into a scratch database at least once per month.

## CI/CD

`.github/workflows/ci.yml` runs on push and pull request:
- Backend: installs `requirements-render.txt` + `pytest`, runs backend tests, validates env config, checks the RAG benchmark has 200+ verified pairs.
- Frontend: `npm ci`, `npm test`, `npm run build`.

No workflow deploys to production automatically. Deploy only after you approve it.
