"""EcoLens AI — FastAPI Backend Entry Point.

Follows Gen AI Project Guidance PPT:
- FastAPI + Uvicorn (`uvicorn main:app --host 0.0.0.0 --port $PORT`)
- CORS locked via FRONTEND_URL
- Prometheus /metrics via prometheus-fastapi-instrumentator + custom LLM metrics
- Clean /health endpoint for Render deployment checks
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

from app.config import SUPPORTED_LANGUAGES, settings
from app.db import db
from app.metrics import (
    get_active_users_count,
    get_total_users_cached,
    get_unique_visitors_count,
    record_active_user,
    set_total_users,
)
from app.routers import auth, chat, classify, engagement, guides, history, tools, voice
from app.security import SECURITY_HEADERS, ai_rate_limiter
from app.services.llm_service import LLMCallError, LLMNotConfiguredError, LLMRateLimitError
from app.services.rag_service import rag_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting %s backend...", settings.app_name)
    if settings.jwt_secret == "ecolens-dev-secret-change-in-production":
        logger.warning(
            "JWT_SECRET is using the built-in development value. "
            "Set a long random JWT_SECRET in backend/.env before going live."
        )
    try:
        import anyio

        # Expand worker thread pool so 100 concurrent sync DB/AI/auth requests stay responsive
        anyio.to_thread.current_default_thread_limiter().total_tokens = 80
    except Exception as exc:
        logger.warning("Could not tune thread limiter: %s", exc)
    rag_service.initialize()
    try:
        set_total_users(db.count_users())
    except Exception as exc:
        logger.warning("Could not seed total users metric: %s", exc)
    yield
    logger.info("Shutting down %s backend.", settings.app_name)


app = FastAPI(
    title=f"{settings.app_name} API",
    description=(
        "AI-powered waste segregation and recycling assistant combining Computer Vision, "
        "RAG (all-MiniLM-L6-v2 + FAISS), Groq Cloud LLMs, multilingual Eco-Chatbot & Voice."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS (PPT Slide 35 — update FRONTEND_URL on Render to deployed Vercel domain)
_is_local_dev = all(
    ("localhost" in o or "127.0.0.1" in o) for o in settings.cors_origins
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$" if _is_local_dev else None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Prometheus HTTP metrics exposed at /metrics (PPT Slide 37)
# Compatibility shim for FastAPI 0.16x `_IncludedRouter` entries with instrumentator 7.x
from prometheus_fastapi_instrumentator import routing as _prom_routing
from starlette.routing import Match as _StarletteMatch, Mount as _StarletteMount


def _safe_get_route_name(scope, routes, route_name=None):
    for route in routes:
        match, child_scope = route.matches(scope)
        if match == _StarletteMatch.FULL:
            child_scope = {**scope, **child_scope}
            if hasattr(route, "path"):
                name = route.path
                if isinstance(route, _StarletteMount) and route.routes:
                    child_name = _safe_get_route_name(child_scope, route.routes, name)
                    return (name + child_name) if child_name is not None else None
                return name
            sub_routes = getattr(route, "routes", None) or getattr(
                getattr(route, "router", None), "routes", None
            )
            if sub_routes:
                sub_name = _safe_get_route_name(child_scope, sub_routes, route_name)
                if sub_name is not None:
                    prefix = getattr(route, "prefix", "") or ""
                    return f"{prefix}{sub_name}"
            return scope.get("path")
        elif match == _StarletteMatch.PARTIAL and route_name is None and hasattr(route, "path"):
            route_name = route.path
    return None


_prom_routing._get_route_name = _safe_get_route_name
Instrumentator().instrument(app).expose(app)


@app.middleware("http")
async def security_guard(request: Request, call_next):
    """Add security headers and limit AI endpoint calls per signed-in account."""
    path = request.url.path
    ai_prefixes = (
        "/api/classify",
        "/api/chat",
        "/api/voice",
        "/api/composting",
        "/api/reuse",
        "/api/plans",
        "/api/posters",
        "/api/quiz",
    )
    if request.method != "OPTIONS" and path.startswith(ai_prefixes):
        auth_header = request.headers.get("authorization") or ""
        client_id = (request.headers.get("x-client-id") or "").strip()
        forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        ip = forwarded or (request.client.host if request.client else "unknown")
        identity = auth_header or client_id or ip
        allowed, retry_after = ai_rate_limiter.check(identity)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "You are sending requests too fast. Please wait a moment and try again.",
                    "code": "RATE_LIMITED",
                },
                headers={"Retry-After": str(retry_after)},
            )
    response = await call_next(request)
    for header, value in SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    return response


@app.middleware("http")
async def track_active_users(request: Request, call_next):
    path = request.url.path
    if path not in ("/metrics", "/health", "/", "/docs", "/openapi.json") and request.method != "OPTIONS":
        client_id = (request.headers.get("x-client-id") or "").strip()
        auth_header = request.headers.get("authorization") or ""
        forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        ip = forwarded or (request.client.host if request.client else "unknown")
        ua = request.headers.get("user-agent") or ""
        # Prioritize per-browser X-Client-Id so 100 students on shared campus Wi-Fi count individually
        raw_key = client_id or auth_header or f"{ip}|{ua[:64]}"
        record_active_user(raw_key)
    return await call_next(request)


# --- Clean error mapping for upstream AI errors ---

@app.exception_handler(LLMNotConfiguredError)
async def handle_llm_not_configured(_: Request, exc: LLMNotConfiguredError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc), "code": "GROQ_KEY_MISSING"})


@app.exception_handler(LLMRateLimitError)
async def handle_llm_rate_limit(_: Request, exc: LLMRateLimitError) -> JSONResponse:
    return JSONResponse(status_code=429, content={"detail": str(exc), "code": "GROQ_RATE_LIMIT"})


@app.exception_handler(LLMCallError)
async def handle_llm_error(_: Request, exc: LLMCallError) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(exc), "code": "GROQ_UPSTREAM_ERROR"})


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    headers = {}
    origin = request.headers.get("origin") or ""
    if origin and (origin in settings.cors_origins or _is_local_dev):
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
    return JSONResponse(
        status_code=500,
        content={
            "detail": "The server hit a temporary error while processing that request. Please try again in a moment.",
            "code": "INTERNAL_ERROR",
        },
        headers=headers,
    )


# --- Health Check (PPT Slide 84) ---

@app.get("/health", tags=["System"])
async def health() -> dict:
    from app.services.waste_service import waste_service

    return {
        "status": "ok",
        "app": settings.app_name,
        "groq_configured": settings.groq_configured,
        "gemini_configured": settings.gemini_configured,
        "mistral_configured": settings.mistral_configured,
        "openrouter_configured": settings.openrouter_configured,
        "roboflow_configured": settings.roboflow_configured,
        "roboflow_status": waste_service.last_roboflow_status,
        "db_mode": db.mode,
        "rag_mode": rag_service.active_mode,
        "rag_chunks": rag_service.chunk_count,
        "total_users": get_total_users_cached(),
        "active_users_5m": get_active_users_count(),
        "unique_visitors": get_unique_visitors_count(),
        "langfuse_configured": settings.langfuse_configured,
        "models": {
            "text": settings.groq_model,
            "vision": settings.groq_vision_model,
            "whisper": settings.groq_whisper_model,
            "embedding": settings.embedding_model,
            "segmentation": settings.roboflow_model_id if settings.roboflow_configured else None,
        },
        "supported_languages": SUPPORTED_LANGUAGES,
    }


@app.post("/api/visit", tags=["System"])
async def record_visit() -> dict:
    """Lightweight zero-cost beacon fired when a user opens the website (e.g., via QR code)."""
    return {
        "ok": True,
        "total_users": get_total_users_cached(),
        "active_users_5m": get_active_users_count(),
        "unique_visitors": get_unique_visitors_count(),
    }


@app.get("/", tags=["System"])
async def root() -> dict:
    return {
        "app": settings.app_name,
        "status": "running",
        "docs": "/docs",
        "health": "/health",
        "metrics": "/metrics",
    }


# --- Feature Routers ---
app.include_router(auth.router)
app.include_router(classify.router)
app.include_router(guides.router)
app.include_router(tools.router)
app.include_router(history.router)
app.include_router(engagement.router)
app.include_router(chat.router)
app.include_router(voice.router)
