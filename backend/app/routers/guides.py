"""Material & E-Waste Reference Guides routes (#7, #8) with reliable 5-language translation."""

from __future__ import annotations

import logging
import re

from fastapi import APIRouter, HTTPException, Query

from app.config import CATEGORY_META, language_name, normalize_language, settings
from app.services.llm_service import llm_service
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/guides", tags=["Material Guides"])

# In-memory translation cache: (material, lang) -> translated guide payload
_GUIDE_TRANSLATION_CACHE: dict[tuple[str, str], dict] = {}

_LOCAL_GUIDE_TITLES = {
    "te": {
        "plastic": "ప్లాస్టిక్ వ్యర్థాల గైడ్",
        "paper": "పేపర్ & కార్డ్‌బోర్డ్ గైడ్",
        "metal": "లోహ వ్యర్థాల గైడ్",
        "glass": "గాజు వ్యర్థాల గైడ్",
        "organic": "సేంద్రీయ / తడి చెత్త గైడ్",
        "electronic": "ఇ-వ్యర్థాలు & ప్రమాదకర వ్యర్థాల గైడ్",
    },
    "hi": {
        "plastic": "प्लास्टिक कचरा गाइड",
        "paper": "कागज़ और गत्ता गाइड",
        "metal": "धातु कचरा गाइड",
        "glass": "कांच कचरा गाइड",
        "organic": "जैविक / गीला कचरा गाइड",
        "electronic": "ई-कचरा और खतरनाक कचरा गाइड",
    },
    "ta": {
        "plastic": "பிளாஸ்டிக் கழிவு வழிகாட்டி",
        "paper": "காகிதம் & அட்டை வழிகாட்டி",
        "metal": "உலோக கழிவு வழிகாட்டி",
        "glass": "கண்ணாடி கழிவு வழிகாட்டி",
        "organic": "மக்கும் கழிவு வழிகாட்டி",
        "electronic": "மின்-கழிவு & அபாயகர கழிவு வழிகாட்டி",
    },
    "kn": {
        "plastic": "ಪ್ಲಾಸ್ಟಿಕ್ ತ್ಯಾಜ್ಯ ಮಾರ್ಗದರ್ಶಿ",
        "paper": "ಕಾಗದ & ರಟ್ಟು ಮಾರ್ಗದರ್ಶಿ",
        "metal": "ಲೋಹ ತ್ಯಾಜ್ಯ ಮಾರ್ಗದರ್ಶಿ",
        "glass": "ಗಾಜು ತ್ಯಾಜ್ಯ ಮಾರ್ಗದರ್ಶಿ",
        "organic": "ಸಾವಯವ / ಹಸಿ ಕಸ ಮಾರ್ಗದರ್ಶಿ",
        "electronic": "ಇ-ತ್ಯಾಜ್ಯ & ಅಪಾಯಕಾರಿ ತ್ಯಾಜ್ಯ ಮಾರ್ಗದರ್ಶಿ",
    },
}


def _parse_translated_markdown(text: str) -> list[dict[str, str]]:
    """Parse translated `## heading` markdown into clean section dicts."""
    sections: list[dict[str, str]] = []
    cur_title = ""
    cur_lines: list[str] = []
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            body = "\n".join(cur_lines).strip()
            if cur_title and body:
                sections.append({"heading": cur_title, "body": body})
            cur_title = line[3:].strip()
            cur_lines = []
        elif line.startswith("# "):
            continue
        else:
            cleaned = re.sub(r"^###\s*", "", raw_line)
            cur_lines.append(cleaned)
    body = "\n".join(cur_lines).strip()
    if cur_title and body:
        sections.append({"heading": cur_title, "body": body})
    return sections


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
        clean_secs = [
            {"heading": s["heading"], "body": re.sub(r"^###\s*", "", s["body"], flags=re.M)}
            for s in (guide.get("sections") or [])
            if s.get("body", "").strip()
        ]
        return {**guide, "sections": clean_secs, "language": "en"}

    cache_key = (guide["key"], code)
    if cache_key in _GUIDE_TRANSLATION_CACHE:
        return _GUIDE_TRANSLATION_CACHE[cache_key]

    lang_label = language_name(code)
    source_sections = [s for s in (guide.get("sections") or []) if s.get("body", "").strip()]

    # Translate plain Markdown (NOT fragile giant JSON!) so ALL regional scripts work reliably
    md_block = "\n\n".join(
        f"## {s['heading']}\n{re.sub(r'^###\s*', '', s['body'], flags=re.M)}"
        for s in source_sections
    )
    prompt = (
        f"Translate the ENTIRE markdown guide below into natural, clear {lang_label} script.\n"
        f"Rules:\n"
        f"- Keep EVERY section header starting with `## ` and translate the header text too.\n"
        f"- Translate EVERY bullet point and tip completely into {lang_label}.\n"
        f"- Keep only standard codes like PET, HDPE, PVC, LDPE, PP, PS, CFL, LED, PCB, #1-#7 where helpful.\n"
        f"- Do NOT omit any section or line. Do NOT wrap output in code fences.\n\n"
        f"{md_block}"
    )

    try:
        translated_md = llm_service.chat_text(
            [
                {
                    "role": "system",
                    "content": f"You are an expert technical translator. Output ONLY natural {lang_label} markdown.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.15,
            max_tokens=4000,
            json_mode=False,
            trace_name=f"translate-guide-{code}",
        )
        translated_md = re.sub(r"^```(?:markdown|md)?\s*", "", translated_md.strip(), flags=re.I)
        translated_md = re.sub(r"\s*```$", "", translated_md)
        parsed = _parse_translated_markdown(translated_md)
        if not parsed and translated_md.strip():
            parsed = [
                {
                    "heading": _LOCAL_GUIDE_TITLES.get(code, {}).get(guide["key"], guide["key"]),
                    "body": translated_md.strip(),
                }
            ]
        # Never return or cache empty/blank sections — fall back cleanly to source if model returned empty
        total_len = sum(len(s.get("body", "")) for s in parsed)
        if total_len < 80:
            raise ValueError(f"Empty translation returned for {guide['key']} ({code})")
        result = {
            **guide,
            "title": _LOCAL_GUIDE_TITLES.get(code, {}).get(guide["key"], guide["key"].title()),
            "sections": parsed,
            "language": code,
        }
        _GUIDE_TRANSLATION_CACHE[cache_key] = result
        return result
    except Exception as exc:
        logger.warning("Guide translation fallback to English (%s): %s", code, exc)
        return {**guide, "language": "en"}
