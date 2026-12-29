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
| POST | `/signup` | No | Name, email, password (6+ chars, letter + digit), preferred_language |
| POST | `/login` | No | Returns JWT (7-day TTL, includes `iat`, `jti`, `tv`) |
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

## Rate limits

AI endpoints allow 60 calls per minute per identity (Bearer token, then `X-Client-Id`, then IP). Exceeding the limit returns `429` with `Retry-After` and code `RATE_LIMITED`.

Login allows 5 failed attempts per account per 15 minutes, then returns `429`.
