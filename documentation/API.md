# EcoLens AI — API Reference

Base URL (local): `http://localhost:8000`. Interactive docs: `/docs`.

All error responses use a consistent shape:

```json
{"detail": "human readable message", "code": "ERROR_CODE"}
```

Validation errors add `errors: [{field, message}]` with code `VALIDATION_ERROR`.

## System

| Method | Path | Auth | Notes |
| :--- | :--- | :--- | :--- |
| GET | `/` | No | Service info |
| GET | `/health` | No | Readiness info, configured providers, RAG chunk count, rate limiter backend |
| GET | `/health/live` | No | Liveness probe |
| GET | `/health/ready` | No | RAG loaded and DB reachable (`503` when not ready) |
| GET | `/metrics` | No | Prometheus metrics |
| POST | `/api/visit` | No | Visit beacon |

## Authentication (`/api/auth`)

| Method | Path | Auth | Notes |
| :--- | :--- | :--- | :--- |
| POST | `/signup` | No | Name (2+ chars), email, password (8+ chars, letter + digit), preferred_language |
| POST | `/login` | No | Returns JWT with `iss=ecolens-ai`, `aud=ecolens-ai-web`, `iat`, `jti`, `tv`, `exp` (`JWT_TTL_HOURS`, default 7 days). Legacy password hashes are upgraded on success |
| GET | `/me` | Bearer | Current profile |
| POST | `/change-password` | Bearer | Verifies current password, revokes old tokens, returns a fresh `token` |
| POST | `/logout-all` | Bearer | Revokes every token for the account |
| POST | `/forgot-password` | No | Always returns generic success. Sends SMTP mail if configured. With `ALLOW_DEV_RESET_TOKEN=true` in non-production, returns `dev_reset_token` |
| POST | `/reset-password` | No | Consumes a single-use token (30 min default), updates password, revokes old tokens |

## Classification (`/api/classify`)

| Method | Path | Auth | Notes |
| :--- | :--- | :--- | :--- |
| POST | `/image` | Bearer | multipart `file` (JPG/PNG/WebP, magic bytes checked, max `MAX_IMAGE_MB`) + `language`. Response includes `image_quality`, `quality_warnings`, per-item `confidence_level`, `uncertainty`, `is_uncertain`, `is_unknown` |
| POST | `/text` | Bearer | JSON `{text, language}` |

## History & insights

| Method | Path | Auth |
| :--- | :--- | :--- |
| GET | `/api/history?category=&search=&limit=` | Bearer |
| DELETE | `/api/history/{record_id}` | Bearer |
| GET | `/api/summary?period=daily|weekly&language=` | Bearer |

## Tools, guides, engagement, chat, voice

| Method | Path | Auth | Notes |
| :--- | :--- | :--- | :--- |
| GET | `/api/guides` | No | Material guide list |
| GET | `/api/guides/{material}?lang=` | No | Guide sections + `provenance` metadata |
| POST | `/api/composting` | Bearer | Composting plan |
| POST | `/api/reuse` | Bearer | Reuse ideas |
| POST | `/api/plans/household` | Bearer | Household plan (saved) |
| GET | `/api/plans` | Bearer | Saved plans |
| POST | `/api/posters/generate` | Bearer | Awareness poster content |
| GET | `/api/posters` | Bearer | Saved posters |
| POST | `/api/quiz/generate` | Bearer | Quiz without answer keys |
| POST | `/api/quiz/submit` | Bearer | Score + explanations |
| GET | `/api/quiz/history` | Bearer | Attempts |
| POST | `/api/chat` | Bearer | RAG-grounded reply + sources |
| GET | `/api/chat/sessions` | Bearer | Session list |
| GET | `/api/chat/sessions/{id}` | Bearer | Session messages |
| DELETE | `/api/chat/sessions/{id}` | Bearer | Delete session |
| POST | `/api/voice/transcribe` | Bearer | Audio upload -> text |
| POST | `/api/voice/speak` | No | Text -> MP3 |

## Rate limits and client IP

AI endpoints allow 60 calls per minute per identity: verified JWT `sub` for signed-in requests, otherwise the real client IP. `X-Client-Id` is not trusted for rate limiting, and raw Bearer token strings are never used as keys (tokens rotate). Exceeding the limit returns `429` with `Retry-After` and code `RATE_LIMITED`.

Client IP comes from `request.client.host`. `X-Forwarded-For` is used only when `TRUSTED_PROXY_HOPS` is above 0 (`1` on Render). With hops set, the right-most trusted entries are read first and the spoofable left prefix is ignored.

Auth endpoints: signup/login/forgot/reset allow 120 requests per minute per client IP. Forgot-password allows 5 reset emails per account hash per 15 minutes. Login allows 5 failed attempts per account per 15 minutes, then returns `429`. When `REDIS_URL` is set, the AI limiter, auth limiter, password-reset limiter, and login throttle are shared through Redis; otherwise each process uses its in-memory store.

If MongoDB is configured in production and unreachable, private endpoints return `503` with code `DATABASE_UNAVAILABLE`, and `/health/ready` returns `503` with `db: false`.
