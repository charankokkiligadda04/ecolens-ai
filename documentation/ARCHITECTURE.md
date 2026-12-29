# EcoLens AI — Architecture

## System overview

```mermaid
flowchart LR
    U[Browser / Mobile Web] -->|HTTPS| F[React + Vite Frontend<br/>Vercel]
    F -->|REST + JWT| B[FastAPI Backend<br/>Render / local]
    B --> A[Auth service<br/>JWT + token_version + PBKDF2]
    B --> R[Rate limiter<br/>Redis or memory]
    B --> V[Vision pipeline<br/>Roboflow + YOLO + VLM]
    B --> G[RAG service<br/>BM25 + TF-IDF + FAISS + rerank]
    B --> L[LLM failover<br/>Groq, Gemini, Mistral, OpenRouter]
    B --> D[(MongoDB Atlas<br/>or in-memory fallback)]
    V --> Q[Image quality check<br/>blur, light, resolution]
    V --> C[Calibration + uncertainty]
    G --> K[docs/ Markdown<br/>provenance frontmatter]
    B --> M[/metrics Prometheus/]
    B --> T[Langfuse tracing]
```

## Request flow: image classification

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI /api/classify/image
    participant Q as Image quality
    participant V as Vision pipeline
    participant R as RAG
    participant L as LLM
    participant DB as MongoDB
    U->>API: multipart image + JWT
    API->>API: check auth, size limit, magic bytes
    API->>Q: blur / brightness / resolution
    API->>V: Roboflow + optional local YOLO
    V->>V: fuse masks, dedupe by IoU, align polygons
    API->>L: VLM detection + relabel (fallback chain, circuit breakers)
    API->>R: hybrid retrieval (BM25 + TF-IDF/FAISS, RRF, rerank)
    API->>L: RAG-grounded 5-bin classification
    API->>V: deterministic safety overrides, calibration, uncertainty
    API->>DB: save per-user record
    API-->>U: items + masks + quality + uncertainty + sources
```

## Backend modules

| Module | Responsibility |
| :--- | :--- |
| `backend/main.py` | App factory, CORS, security headers, request IDs, access logs, health probes, error mapping |
| `backend/app/config.py` | Environment settings and production config validation |
| `backend/app/db.py` | MongoDB repository with reconnect + in-memory fallback, indexes, password reset tokens |
| `backend/app/security.py` | Sliding-window rate limiter (Redis or memory), login throttle, password policy, upload signature checks |
| `backend/app/routers/auth.py` | Signup, login, JWT lifecycle (iat, jti, tv), password change/reset, logout-all |
| `backend/app/routers/classify.py` | Image/text classification endpoints |
| `backend/app/routers/tools.py` | Composting, reuse, household plans |
| `backend/app/routers/engagement.py` | Posters, quizzes |
| `backend/app/routers/chat.py` | RAG eco-chat sessions |
| `backend/app/routers/voice.py` | Whisper STT and gTTS speech |
| `backend/app/services/waste_service.py` | Orchestrates vision + RAG + LLM + caching + deterministic rules |
| `backend/app/services/vision_engine.py` | Local YOLO adapter, hybrid fusion, calibration, uncertainty, polygon alignment |
| `backend/app/services/image_quality.py` | Blur/brightness/resolution validation |
| `backend/app/services/rag_service.py` | Provenance-aware chunking, BM25 + dense hybrid retrieval, RRF, reranking, multilingual expansion |
| `backend/app/services/llm_service.py` | Provider failover with circuit breakers, metrics, Langfuse tracing |
| `backend/app/services/resilience.py` | Retry with backoff and circuit breaker |
| `backend/app/services/email_service.py` | Optional SMTP password reset mail |
| `backend/app/logging_config.py` | Text or JSON structured logs |
| `backend/ml/` | Dataset validation/splitting, YOLO training/eval, metrics, benchmark |
| `backend/eval/` | Verified RAG QA benchmark and evaluation script |

## Data isolation

- Every private collection row is keyed by `client_id = "user-" + <JWT sub>`.
- `require_user` verifies signature, expiry, `iat`, `jti`, and `token_version`.
- Password change, password reset, and logout-all bump `token_version`, which revokes every older token.
- Every query filters on the authenticated scope. Cross-user reads/deletes return 404.

## Caching and cost control

- Classification results are cached by SHA-256 of image bytes (or normalized text) with a thread-safe single-flight so identical concurrent calls share one AI request.
- Chat uses a 15-minute cache for single-turn context-free questions.
- Circuit breakers skip failing failover providers for 30 seconds after 5 failures.

## Known limits

- In-memory rate limiting and caching are per process. Set `REDIS_URL` for shared rate limits across instances.
- MongoDB repository reconnects once on error and then raises; it does not queue writes.
- Dense FAISS retrieval is enabled only when `sentence-transformers` and `faiss-cpu` are installed.
- Local YOLO inference is enabled only when `ultralytics` is installed and `YOLO_MODEL_PATH` is set.
