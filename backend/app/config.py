"""Centralized environment configuration for EcoLens AI backend."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DOCS_DIR = PROJECT_ROOT / "docs"
DATA_DIR = BACKEND_DIR / "data"

load_dotenv(BACKEND_DIR / ".env")

SUPPORTED_LANGUAGES: dict[str, dict[str, str]] = {
    "en": {"name": "English", "native": "English", "tts_code": "en", "bcp47": "en-IN"},
    "te": {"name": "Telugu", "native": "తెలుగు", "tts_code": "te", "bcp47": "te-IN"},
    "hi": {"name": "Hindi", "native": "हिन्दी", "tts_code": "hi", "bcp47": "hi-IN"},
    "ta": {"name": "Tamil", "native": "தமிழ்", "tts_code": "ta", "bcp47": "ta-IN"},
    "kn": {"name": "Kannada", "native": "ಕನ್ನಡ", "tts_code": "kn", "bcp47": "kn-IN"},
}

CATEGORY_META: dict[str, dict[str, str]] = {
    "biodegradable": {
        "label": "Biodegradable",
        "bin": "Green Bin (Wet / Compost)",
        "color": "#10B981",
    },
    "recyclable": {
        "label": "Recyclable",
        "bin": "Blue Bin (Clean Dry Waste)",
        "color": "#0EA5E9",
    },
    "hazardous": {
        "label": "Hazardous",
        "bin": "Red Bin (Domestic Hazardous)",
        "color": "#F43F5E",
    },
    "electronic": {
        "label": "Electronic (E-Waste)",
        "bin": "Orange / Authorized E-Waste Drop-off",
        "color": "#F59E0B",
    },
    "residual": {
        "label": "Residual / Non-Recyclable",
        "bin": "Grey Bin (General / Sanitary Waste)",
        "color": "#64748B",
    },
}


def _split_origins(raw: str) -> list[str]:
    origins = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    if not origins:
        return ["http://localhost:5173", "http://127.0.0.1:5173"]
    return origins


@dataclass
class Settings:
    app_name: str = os.getenv("APP_NAME", "EcoLens AI")

    # Groq Cloud API (never hardcode models in business logic)
    groq_api_key: str = os.getenv("GROQ_API_KEY", "").strip()
    groq_model: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()
    groq_vision_model: str = os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b").strip()
    groq_whisper_model: str = os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3-turbo").strip()

    # RAG & Embeddings
    embedding_mode: str = os.getenv("EMBEDDING_MODE", "local").strip().lower()
    embedding_model: str = os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    ).strip()
    hf_api_token: str = os.getenv("HF_API_TOKEN", "").strip()
    rag_top_k: int = int(os.getenv("RAG_TOP_K", "4"))

    # MongoDB Atlas
    mongodb_uri: str = os.getenv("MONGODB_URI", "").strip()
    mongodb_db_name: str = os.getenv("MONGODB_DB_NAME", "waste_assistant").strip()

    # Langfuse Cloud
    langfuse_public_key: str = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
    langfuse_secret_key: str = os.getenv("LANGFUSE_SECRET_KEY", "").strip()
    langfuse_host: str = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com").strip()

    # CORS & limits
    cors_origins: list[str] = field(
        default_factory=lambda: _split_origins(
            os.getenv("FRONTEND_URL", "http://localhost:5173,http://127.0.0.1:5173")
        )
    )
    max_image_mb: int = int(os.getenv("MAX_IMAGE_MB", "8"))
    max_audio_mb: int = int(os.getenv("MAX_AUDIO_MB", "10"))
    max_chat_history: int = 8

    @property
    def groq_configured(self) -> bool:
        return bool(self.groq_api_key)

    @property
    def langfuse_configured(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @property
    def mongo_configured(self) -> bool:
        return bool(self.mongodb_uri)


settings = Settings()


def normalize_language(lang: str | None) -> str:
    code = (lang or "en").strip().lower().split("-")[0]
    return code if code in SUPPORTED_LANGUAGES else "en"


def language_name(lang: str | None) -> str:
    return SUPPORTED_LANGUAGES[normalize_language(lang)]["name"]
