"""Temporal activity wrappers for the household waste plan process.

App modules are imported inside each activity body so the workflow test needs no
application dependencies. Each wrapper returns plain dicts with no secrets.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from temporalio import activity

_BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"


def _load_app_modules() -> None:
    """Put the FastAPI backend package on sys.path for the real activity body."""
    backend = str(_BACKEND_DIR)
    if backend not in sys.path:
        sys.path.insert(0, backend)


@activity.defn
def search_waste_rules(query: str) -> dict[str, Any]:
    """Step 1: retrieve waste rules. Wraps rag_service.search."""
    _load_app_modules()
    from app.services.rag_service import rag_service

    chunks = rag_service.search(query)
    return {"chunks": chunks}


@activity.defn
def generate_plan_text(request: dict[str, Any]) -> dict[str, Any]:
    """Step 2: draft the plan JSON. Wraps llm_service.chat_text."""
    _load_app_modules()
    from app.config import language_name, normalize_language
    from app.services.llm_service import llm_service
    from app.services.waste_service import _format_rag_context

    lang = normalize_language(str(request.get("language") or "en"))
    lang_label = language_name(lang)
    chunks = request.get("chunks") or []
    prompt = (
        "Create a practical household waste management plan:\n"
        f"- Size: {request.get('household_size')} people\n"
        f"- Space: {request.get('living_space')}\n"
        f"- Challenges: {request.get('challenges') or ['general segregation']}\n"
        f"- Composting interest: {request.get('has_compost_interest')}\n"
        f"Reference rules:\n{_format_rag_context(chunks)}\n\n"
        f"Return ONLY valid JSON with all prose in {lang_label}:\n"
        '{"title": str, "bin_setup": [{"bin": str, "color": str, "location": str, "what_goes_in": str}], '
        '"daily_routine": [str], "weekly_routine": [str], "monthly_ewaste_hazardous": [str], '
        '"reduction_goals": [str], "estimated_diversion_target": str}'
    )
    raw = llm_service.chat_text(
        [{"role": "user", "content": prompt}],
        json_mode=True,
        max_tokens=2400,
        trace_name="household-plan",
    )
    return {"raw": raw, "language": lang}


@activity.defn
def parse_plan(raw: str) -> dict[str, Any]:
    """Step 3: parse the model JSON reply. Wraps llm_service.extract_json."""
    _load_app_modules()
    from app.services.llm_service import extract_json

    return {"plan": extract_json(raw)}


@activity.defn
def save_household_plan(request: dict[str, Any]) -> dict[str, Any]:
    """Step 4: store the plan. Wraps db.save_plan."""
    _load_app_modules()
    from app.db import db

    plan_id = db.save_plan(
        {
            "client_id": str(request.get("client_id") or "default-client"),
            "household_size": request["household_size"],
            "living_space": request["living_space"],
            "language": request["language"],
            "plan_json": request["plan"],
        }
    )
    return {"plan_id": plan_id}
