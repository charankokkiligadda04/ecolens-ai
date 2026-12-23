"""Material & E-Waste Reference Guides routes (#7, #8) with dynamic 5-language translation."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query

from app.config import CATEGORY_META, language_name, normalize_language, settings
from app.services.llm_service import extract_json, llm_service
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/guides", tags=["Material Guides"])

# In-memory translation cache: (material, lang) -> translated guide payload
_GUIDE_TRANSLATION_CACHE: dict[tuple[str, str], dict] = {}


@router.get("")
async def list_guides() -> dict:
    return {
        "categories": CATEGORY_META,
        "guides": rag_service.list_guides(),
    }


@router.get("/{material}")
async def get_guide(
    material: str,
    lang: str = Query("en"),
) -> dict:
    guide = rag_service.get_guide(material)
    if guide is None:
        raise HTTPException(
            status_code=404,
            detail=f"No guide found for '{material}'. Try: plastic, paper, metal, glass, organic, or electronic.",
        )

    code = normalize_language(lang)
    if code == "en" or not settings.groq_configured:
        return {**guide, "language": "en"}

    cache_key = (guide["key"], code)
    if cache_key in _GUIDE_TRANSLATION_CACHE:
        return _GUIDE_TRANSLATION_CACHE[cache_key]

    lang_label = language_name(code)
    source_sections = [
        {"heading": s["heading"], "body": s["body"].replace("### ", "")}
        for s in (guide.get("sections") or [])
    ]
    prompt = (
        f"Translate the following waste-management material guide COMPLETELY into natural, clear {lang_label} "
        f"(keep only standard technical acronyms like PET, HDPE, PVC, LDPE, PP, PS, CFL, LED, PCB in parentheses if helpful).\n"
        f"Return ONLY a valid JSON object matching:\n"
        f'{{"title": "translated guide title", "sections": [{{"heading": "...", "body": "..."}}]}}\n\n'
        f"Input sections:\n{source_sections}"
    )
    try:
        raw = llm_service.chat_text(
            [{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=2200,
            json_mode=True,
            trace_name="translate-material-guide",
        )
        parsed = extract_json(raw)
        translated_sections = parsed.get("sections") or source_sections
        result = {
            **guide,
            "title": parsed.get("title") or guide["key"].title(),
            "sections": translated_sections,
            "language": code,
        }
        _GUIDE_TRANSLATION_CACHE[cache_key] = result
        return result
    except Exception as exc:
        logger.warning("Guide translation fallback to English (%s): %s", code, exc)
        return {**guide, "language": "en"}
