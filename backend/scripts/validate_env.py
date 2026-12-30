"""Environment validation CLI.

Checks required and recommended environment variables without printing secret
values. Exit code 1 when a production configuration has blocking problems.

Usage:
    python scripts/validate_env.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402


def main() -> int:
    problems = settings.validate()
    info = {
        "app_env": settings.app_env,
        "mongodb_configured": settings.mongo_configured,
        "groq_configured": settings.groq_configured,
        "gemini_configured": settings.gemini_configured,
        "mistral_configured": settings.mistral_configured,
        "openrouter_configured": settings.openrouter_configured,
        "roboflow_configured": settings.roboflow_configured,
        "langfuse_configured": settings.langfuse_configured,
        "smtp_configured": settings.smtp_configured,
        "redis_rate_limiter_configured": bool(settings.redis_url),
        "yolo_configured": bool(settings.yolo_model_path),
        "embedding_mode": settings.embedding_mode,
        "problems": problems,
    }
    print(json.dumps(info, indent=2))
    if settings.is_production and problems:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
