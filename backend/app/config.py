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

LOCALIZED_BINS: dict[str, dict[str, str]] = {
    "en": {
        "biodegradable": "Green Bin (Wet / Compost)",
        "recyclable": "Blue Bin (Clean Dry Waste)",
        "hazardous": "Red Bin (Domestic Hazardous)",
        "electronic": "Orange / Authorized E-Waste Drop-off",
        "residual": "Grey Bin (General / Sanitary Waste)",
    },
    "te": {
        "biodegradable": "ఆకుపచ్చ డబ్బా (తడి చెత్త / కంపోస్ట్)",
        "recyclable": "నీలం డబ్బా (శుభ్రమైన పొడి చెత్త)",
        "hazardous": "ఎరుపు డబ్బా (ప్రమాదకర గృహ వ్యర్థాలు)",
        "electronic": "నారింజ / అధికారిక ఇ-వ్యర్థాల కేంద్రం",
        "residual": "బూడిద డబ్బా (సాధారణ / రీసైకిల్ కాని చెత్త)",
    },
    "hi": {
        "biodegradable": "हरा डस्टबिन (गीला कचरा / खाद)",
        "recyclable": "नीला डस्टबिन (साफ सूखा कचरा)",
        "hazardous": "लाल डस्टबिन (खतरनाक घरेलू कचरा)",
        "electronic": "नारंगी / अधिकृत ई-कचरा केंद्र",
        "residual": "स्लेटी डस्टबिन (सामान्य / गैर-रीसायकल कचरा)",
    },
    "ta": {
        "biodegradable": "பச்சை குப்பைத் தொட்டி (ஈரக் கழிவு / உரம்)",
        "recyclable": "நீல குப்பைத் தொட்டி (சுத்தமான உலர் கழிவு)",
        "hazardous": "சிவப்பு குப்பைத் தொட்டி (அபாயகர கழிவு)",
        "electronic": "ஆரஞ்சு / அங்கீகரிக்கப்பட்ட மின்-கழிவு மையம்",
        "residual": "சாம்பல் குப்பைத் தொட்டி (பொது கழிவு)",
    },
    "kn": {
        "biodegradable": "ಹಸಿರು ಬುಟ್ಟಿ (ಹಸಿ ಕಸ / ಕಾಂಪೋಸ್ಟ್)",
        "recyclable": "ನೀಲಿ ಬುಟ್ಟಿ (ಸ್ವಚ್ಛ ಒಣ ಕಸ)",
        "hazardous": "ಕೆಂಪು ಬುಟ್ಟಿ (ಅಪಾಯಕಾರಿ ಗೃಹ ತ್ಯಾಜ್ಯ)",
        "electronic": "ಕಿತ್ತಳೆ / ಅಧಿಕೃತ ಇ-ತ್ಯಾಜ್ಯ ಕೇಂದ್ರ",
        "residual": "ಬೂದು ಬುಟ್ಟಿ (ಸಾಮಾನ್ಯ / ಮರುಬಳಕೆ ಮಾಡಲಾಗದ ಕಸ)",
    },
}


def localized_bin_label(category: str, lang: str | None) -> str:
    code = normalize_language(lang)
    return LOCALIZED_BINS.get(code, LOCALIZED_BINS["en"]).get(
        category, CATEGORY_META.get(category, {}).get("bin", category)
    )


DEFAULT_JWT_SECRET = "ecolens-dev-secret-change-in-production"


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

    # Optional Free Google Gemini API fallback (10–15 RPM, 250K TPM Vision — multiplies free scans ~8x!)
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    # Optional Free Mistral AI API fallback (~30 RPM Vision via Pixtral — pure stdlib, 0 Render RAM!)
    mistral_api_key: str = os.getenv("MISTRAL_API_KEY", "").strip()
    mistral_model: str = os.getenv("MISTRAL_MODEL", "pixtral-12b-2409").strip()

    # Optional Free OpenRouter API fallback (20 RPM free VL/text models — pure stdlib, 0 Render RAM!)
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "").strip()
    openrouter_model: str = os.getenv("OPENROUTER_MODEL", "nvidia/nemotron-nano-12b-v2-vl:free").strip()

    # Optional Free Roboflow Serverless Waste Segmentation (real polygon cutouts, zero Render RAM!)
    roboflow_api_key: str = os.getenv("ROBOFLOW_API_KEY", "").strip()
    roboflow_model_id: str = os.getenv(
        "ROBOFLOW_MODEL_ID", "taco-trash-annotations-in-context/16"
    ).strip()

    # MongoDB Atlas
    mongodb_uri: str = os.getenv("MONGODB_URI", "").strip()
    mongodb_db_name: str = os.getenv("MONGODB_DB_NAME", "waste_assistant").strip()

    # Langfuse Cloud
    langfuse_public_key: str = os.getenv("LANGFUSE_PUBLIC_KEY", "").strip()
    langfuse_secret_key: str = os.getenv("LANGFUSE_SECRET_KEY", "").strip()
    langfuse_host: str = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com").strip()

    # Production / runtime
    app_env: str = os.getenv("APP_ENV", "development").strip().lower()
    log_level: str = os.getenv("LOG_LEVEL", "INFO").strip().upper()
    log_format: str = os.getenv("LOG_FORMAT", "text").strip().lower()

    # Distributed rate limiting (optional Redis; falls back to in-memory)
    redis_url: str = os.getenv("REDIS_URL", "").strip()

    # Trusted reverse-proxy hops for client IP detection (0 = ignore X-Forwarded-For).
    # On Render or similar single-proxy hosts set TRUSTED_PROXY_HOPS=1.
    trusted_proxy_hops: int = int(os.getenv("TRUSTED_PROXY_HOPS", "0"))

    # JWT lifetime in hours
    jwt_ttl_hours: int = int(os.getenv("JWT_TTL_HOURS", "168"))

    # Password recovery (optional SMTP; dev token only when explicitly enabled)
    smtp_host: str = os.getenv("SMTP_HOST", "").strip()
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_username: str = os.getenv("SMTP_USERNAME", "").strip()
    smtp_password: str = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from: str = os.getenv("SMTP_FROM", "").strip()
    password_reset_ttl_minutes: int = int(os.getenv("PASSWORD_RESET_TTL_MINUTES", "30"))
    allow_dev_reset_token: bool = os.getenv("ALLOW_DEV_RESET_TOKEN", "false").strip().lower() in (
        "1",
        "true",
        "yes",
    )

    # Local YOLO model (optional; local training/inference requires `ultralytics`)
    yolo_model_path: str = os.getenv("YOLO_MODEL_PATH", "").strip()
    yolo_confidence: float = float(os.getenv("YOLO_CONFIDENCE", "0.25"))
    # Vision confidence calibration temperature (1.0 = no change; fit on validation data)
    confidence_temperature: float = float(os.getenv("CONFIDENCE_TEMPERATURE", "1.0"))

    # CORS & limits
    cors_origins: list[str] = field(
        default_factory=lambda: _split_origins(
            os.getenv("FRONTEND_URL", "http://localhost:5173,http://127.0.0.1:5173")
        )
    )
    jwt_secret: str = os.getenv("JWT_SECRET", DEFAULT_JWT_SECRET)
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

    @property
    def roboflow_configured(self) -> bool:
        return bool(self.roboflow_api_key and self.roboflow_model_id)

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)

    @property
    def mistral_configured(self) -> bool:
        return bool(self.mistral_api_key)

    @property
    def openrouter_configured(self) -> bool:
        return bool(self.openrouter_api_key)

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from)

    @property
    def is_production(self) -> bool:
        return self.app_env in ("production", "prod")

    def validate(self) -> list[str]:
        """Return a list of environment configuration problems/warnings."""
        problems: list[str] = []
        if self.is_production:
            if self.jwt_secret == DEFAULT_JWT_SECRET or len(self.jwt_secret) < 32:
                problems.append("JWT_SECRET must be a long random value in production.")
            if not self.mongo_configured:
                problems.append("MONGODB_URI is not set; data will not persist in production.")
            if any("localhost" in o or "127.0.0.1" in o for o in self.cors_origins):
                problems.append("FRONTEND_URL contains localhost origins in production.")
            if self.allow_dev_reset_token:
                problems.append("ALLOW_DEV_RESET_TOKEN must be false in production.")
        if self.confidence_temperature <= 0:
            problems.append("CONFIDENCE_TEMPERATURE must be greater than 0; using 1.0.")
        if self.trusted_proxy_hops < 0 or self.trusted_proxy_hops > 10:
            problems.append("TRUSTED_PROXY_HOPS must be between 0 and 10; using 0.")
        if self.jwt_ttl_hours < 1 or self.jwt_ttl_hours > 24 * 90:
            problems.append("JWT_TTL_HOURS must be between 1 and 2160; using 168.")
        return problems


settings = Settings()


def normalize_language(lang: str | None) -> str:
    code = (lang or "en").strip().lower().split("-")[0]
    return code if code in SUPPORTED_LANGUAGES else "en"


def language_name(lang: str | None) -> str:
    return SUPPORTED_LANGUAGES[normalize_language(lang)]["name"]
