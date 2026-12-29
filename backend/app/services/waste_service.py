"""Core orchestration service covering classification, e-waste safety, tools, posters & quizzes."""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from app.config import (
    CATEGORY_META,
    language_name,
    localized_bin_label,
    normalize_language,
    settings,
)
from app.db import db, utcnow
from app.schemas import ClassificationResponse, ClassifiedItem, RAGSource, WasteCategory
from app.services.image_quality import analyze_image_quality, quality_warnings
from app.services.llm_service import extract_json, llm_service
from app.services.rag_service import rag_service
from app.services.vision_engine import (
    calibrate_confidence,
    fuse_segmentations,
    snap_polygon_to_bbox,
    uncertainty_fields,
    yolo_provider,
)

logger = logging.getLogger(__name__)


def _format_rag_context(chunks: list[dict[str, Any]]) -> str:
    if not chunks:
        return "No local rule snippet matched."
    parts = [f"[{c['source']} | {c['section']}]\n{c['full_content']}" for c in chunks]
    return "\n\n---\n\n".join(parts)


def _to_rag_sources(chunks: list[dict[str, Any]]) -> list[RAGSource]:
    return [
        RAGSource(
            source=c["source"],
            section=c["section"],
            score=float(c["score"]),
            excerpt=c["excerpt"],
            chunk_id=c.get("chunk_id"),
            title=c.get("title"),
            source_url=c.get("url"),
            organization=c.get("organization"),
            verified=bool(c.get("verified")),
            updated=c.get("updated"),
        )
        for c in chunks
    ]


def _normalize_category(raw: str | None) -> WasteCategory:
    val = (raw or "residual").strip().lower()
    aliases = {
        "organic": "biodegradable",
        "wet": "biodegradable",
        "compostable": "biodegradable",
        "recycle": "recyclable",
        "dry": "recyclable",
        "e-waste": "electronic",
        "ewaste": "electronic",
        "electronics": "electronic",
        "non-recyclable": "residual",
        "nonrecyclable": "residual",
        "general": "residual",
        "landfill": "residual",
        "toxic": "hazardous",
        "biomedical": "hazardous",
    }
    val = aliases.get(val, val)
    try:
        return WasteCategory(val)
    except ValueError:
        return WasteCategory.residual


def _apply_strict_bin_override(
    raw_item: dict[str, Any],
    english_hint: str,
    lang: str,
) -> dict[str, Any]:
    """Deterministic safety-net rules so obvious items NEVER get misclassified into the wrong bin.

    IMPORTANT: Keep `english_hint` to item name + material (NOT contamination condition text like
    'contaminated with food scraps') so dirty plastic cups/bowls are NEVER forced into biodegradable!
    """
    hint = f"{english_hint} {raw_item.get('item_name', '')} {raw_item.get('material', '')}".lower()
    # Electronic / e-waste (highest priority safety rule)
    ewaste_terms = (
        "battery", "batteries", "aa cell", "aaa cell", "lithium", "power bank",
        "charger", "usb cable", "circuit board", "motherboard", "pcb", "cfl",
        "led bulb", "fluorescent bulb", "smartphone", "earbuds", "earphone",
        "router", "keyboard", "remote control", "e-waste", "electronic waste",
    )
    if any(t in hint for t in ewaste_terms):
        raw_item["category"] = "electronic"
        raw_item["material_group"] = "electronic"
        raw_item["is_ewaste"] = True
        return raw_item

    # Hazardous / biomedical
    hazard_terms = (
        "syringe", "needle", "blood", "band-aid", "bandage", "expired medicine",
        "paracetamol", "tablet", "pesticide", "rat poison", "paint thinner",
        "oil paint", "cleaning acid", "toilet cleaner", "bleach", "acetone",
        "nail polish remover", "aerosol", "brake fluid", "mercury thermometer",
    )
    if any(t in hint for t in hazard_terms):
        raw_item["category"] = "hazardous"
        raw_item["material_group"] = "hazardous"
        return raw_item

    # Broken glass sharp-object safety warning (keep recyclable/residual, just ensure warning!)
    if "broken glass" in hint or "shattered glass" in hint:
        if not raw_item.get("safety_warning"):
            raw_item["safety_warning"] = {
                "te": "పదునైన గాజు ముక్కలు — చేతి తొడుగులు ధరించి మందపాటి కాగితంలో చుట్టి సురక్షితంగా పారవేయండి.",
                "hi": "नुकीले कांच के टुकड़े — दस्ताने पहनकर मोटे कागज में लपेटकर सुरक्षित रूप से निपटान करें।",
                "ta": "கூர்மையான கண்ணாடித் துண்டுகள் — கையுறை அணிந்து தடிமனான காகிதத்தில் சுற்றி அப்புறப்படுத்தவும்.",
                "kn": "ಚೂಪಾದ ಗಾಜಿನ ತುಂಡುಗಳು — ಕೈಗವಸು ಧರಿಸಿ ದಪ್ಪ ಕಾಗದದಲ್ಲಿ ಸುತ್ತಿ ಸುರಕ್ಷಿತವಾಗಿ ವಿಲೇವಾರಿ ಮಾಡಿ.",
            }.get(
                lang,
                "Sharp broken glass hazard — wear gloves and wrap tightly in thick newspaper or cardboard before disposal.",
            )

    # Multi-layer snack wrappers (always plastic group + residual bin — NEVER metal just because foil-lined!)
    wrapper_terms = (
        "snack wrapper", "chips wrapper", "chip bag", "uncle chipps", "uncle chips",
        "multi-layer", "multilayer", "foil wrapper", "foil-lined", "candy wrapper",
        "chocolate wrapper", "biscuit wrapper", "noodle wrapper", "sachet", "lays",
        "kurkure", "plastic film wrapper", "soiled wrapper", "dirty wrapper",
    )
    if any(t in hint for t in wrapper_terms):
        raw_item["category"] = "residual"
        raw_item["material_group"] = "plastic"
        return raw_item

    # Styrofoam / thermocol (always plastic/foam residual — NEVER recyclable, metal, or paper!)
    foam_terms = ("styrofoam", "thermocol", "foam tray", "foam cup", "foam plate", "polystyrene foam")
    if any(t in hint for t in foam_terms):
        raw_item["category"] = "residual"
        raw_item["material_group"] = "plastic"
        return raw_item

    # Non-recyclable residual (common LLM mistake: putting cutlery/straws/ceramic/dirty items in recyclable!)
    residual_terms = (
        "straw", "cutlery", "plastic spoon", "plastic fork", "plastic knife",
        "diaper", "sanitary", "cigarette", "used tissue", "wet tissue", "soiled tissue",
        "ear bud", "cotton swab", "ceramic", "porcelain", "mirror",
        "greasy pizza", "oil-soaked pizza", "laminated cup", "paper coffee cup",
        "rubber slipper", "chappal", "contaminated plastic", "food-stained",
        "curry-stained", "oil-stained", "food-soiled", "greasy container",
        "thermal paper", "receipt", "carbon paper", "bubble wrap", "cling film",
        "cling wrap", "blister pack", "toothpaste tube", "toothbrush",
    )
    if any(t in hint for t in residual_terms):
        raw_item["category"] = "residual"
        return raw_item

    # Check organic item_name directly FIRST when the item itself is obviously food/plant matter
    # (prevents Pass 2 accidentally writing material="plastic" and blocking Apple core -> biodegradable!)
    item_name_low = str(raw_item.get("item_name") or "").lower()
    explicit_bio_names = (
        "banana peel", "fruit peel", "vegetable peel", "apple core", "pear core",
        "food scrap", "onion skin", "tea leaf", "tea leaves", "coffee ground",
        "egg shell", "eggshell", "cooked rice", "biryani", "leftover food",
        "leftover rice", "stale bread", "rotten tomato", "coconut husk",
        "fallen leaf", "dried leaf", "marigold", "flower waste", "flower petal",
        "plant stem", "green stem", "grape", "grapes", "dill", "vegetable trimming",
        "pumpkin peel", "orange peel", "lemon peel", "vegetable scrap", "fruit scrap",
    )
    non_bio_name_markers = (
        "plastic", "styrofoam", "thermocol", "foam", "cup", "cups", "bowl", "bowls",
        "container", "tray", "plate", "bottle", "bag", "wrapper", "packaging",
        "cardboard", "paper", "box", "can", "metal", "glass", "ceramic", "foil",
    )
    if any(t in item_name_low for t in explicit_bio_names) and not any(
        m in item_name_low for m in non_bio_name_markers
    ):
        raw_item["category"] = "biodegradable"
        raw_item["material_group"] = "organic"
        return raw_item

    # Never force packaging/containers/plastic/paper/metal/glass into biodegradable!
    if any(m in item_name_low for m in non_bio_name_markers):
        return raw_item

    # Pure organic / biodegradable food scraps (fallback via english_hint)
    if any(t in hint for t in explicit_bio_names):
        raw_item["category"] = "biodegradable"
        raw_item["material_group"] = "organic"
        return raw_item

    return raw_item


def _bbox_iou(a: list[float] | None, b: list[float] | None) -> float:
    if not a or not b or len(a) != 4 or len(b) != 4:
        return 0.0
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0:
        return 0.0
    area_a = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(1e-6, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / (area_a + area_b - inter)


def _point_in_bbox(pt: list[float] | None, box: list[float] | None) -> bool:
    if not pt or not box or len(pt) != 2 or len(box) != 4:
        return False
    return box[0] <= pt[0] <= box[2] and box[1] <= pt[1] <= box[3]


def _dedupe_spatial_items(items: list[dict[str, Any]], iou_thresh: float = 0.45) -> list[dict[str, Any]]:
    """Keep highest-confidence detection when two polygons/boxes overlap the exact same object."""
    kept: list[dict[str, Any]] = []
    for cand in sorted(items, key=lambda d: float(d.get("confidence", 0.5)), reverse=True):
        if any(_bbox_iou(cand.get("bbox"), k.get("bbox")) > iou_thresh for k in kept):
            continue
        kept.append(cand)
    return kept


def _classify_schema_check_skip(raw: Any) -> bool:
    return bool(raw is True or str(raw).strip().lower() == "true")


def _normalize_coords_to_pct(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Auto-detect and normalize VLM coordinate scales (`0..1`, `0..100`, or Qwen3-VL `0..1000`) to `0..100%`."""
    all_vals: list[float] = []
    for it in items:
        for key in ("point", "bbox"):
            arr = it.get(key)
            if isinstance(arr, (list, tuple)):
                for v in arr:
                    try:
                        all_vals.append(float(v))
                    except (TypeError, ValueError):
                        pass
    if not all_vals:
        return items
    mx = max(all_vals)
    scale = 1.0
    if mx > 100.5:
        scale = 0.1  # Qwen3-VL 0..1000 normalized grid -> 0..100%
    elif mx <= 1.05:
        scale = 100.0  # 0..1 normalized -> 0..100%

    out: list[dict[str, Any]] = []
    for it in items:
        copy = dict(it)
        raw_box = copy.get("bbox")
        if isinstance(raw_box, (list, tuple)) and len(raw_box) == 4:
            try:
                vals = [max(0.0, min(100.0, float(v) * scale)) for v in raw_box]
                # Fix swapped order if model returned [x2, y2, x1, y1]
                x1, x2 = min(vals[0], vals[2]), max(vals[0], vals[2])
                y1, y2 = min(vals[1], vals[3]), max(vals[1], vals[3])
                if x2 > x1 + 1.5 and y2 > y1 + 1.5:
                    copy["bbox"] = [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)]
                else:
                    copy["bbox"] = None
            except (TypeError, ValueError):
                copy["bbox"] = None

        raw_pt = copy.get("point")
        if isinstance(raw_pt, (list, tuple)) and len(raw_pt) == 2:
            try:
                px = max(3.0, min(97.0, float(raw_pt[0]) * scale))
                py = max(3.0, min(97.0, float(raw_pt[1]) * scale))
                copy["point"] = [round(px, 1), round(py, 1)]
            except (TypeError, ValueError):
                copy["point"] = None
        if copy.get("point") is None and copy.get("bbox"):
            b = copy["bbox"]
            copy["point"] = [round((b[0] + b[2]) / 2, 1), round((b[1] + b[3]) / 2, 1)]
        out.append(copy)
    return out


_VAGUE_PILE_MARKERS = (
    "mixed waste", "mixed trash", "mixed garbage", "waste pile", "trash pile",
    "garbage pile", "assorted waste", "miscellaneous waste", "general waste pile",
    "various waste", "unknown waste pile", "mixed waste bag",
)


def _is_vague_pile_label(name: str) -> bool:
    low = str(name or "").strip().lower()
    return any(m in low for m in _VAGUE_PILE_MARKERS)


def _build_classified_item(raw: dict[str, Any], lang: str = "en") -> ClassifiedItem:
    cat = _normalize_category(raw.get("category"))
    meta = CATEGORY_META[cat.value]
    is_ewaste = bool(raw.get("is_ewaste") or cat == WasteCategory.electronic)
    safety = raw.get("safety_warning")
    if cat == WasteCategory.electronic and not safety:
        safety = {
            "te": "దీనిని నలపవద్దు, కాల్చవద్దు లేదా సాధారణ చెత్త డబ్బాలో వేయవద్దు. బ్యాటరీ టెర్మినల్స్‌కు టేప్ వేసి అధికారిక ఇ-వ్యర్థాల కేంద్రంలో ఇవ్వండి.",
            "hi": "इसे कुचलें, जलाएं या सामान्य कूड़ेदान में न फेंकें। बैटरी टर्मिनलों पर टेप लगाकर अधिकृत ई-कचरा केंद्र में दें।",
            "ta": "இதை நசுக்கவோ, எரிக்கவோ அல்லது சாதாரண குப்பைத் தொட்டியில் போடவோ வேண்டாம். அதிகாரப்பூர்வ மின்-கழிவு மையத்தில் வழங்கவும்.",
            "kn": "ಇದನ್ನು ನುಜ್ಜುಗುಜ್ಜು ಮಾಡಬೇಡಿ, ಸುಡಬೇಡಿ ಅಥವಾ ಸಾಮಾನ್ಯ ಕಸದ ಬುಟ್ಟಿಯಲ್ಲಿ ಹಾಕಬೇಡಿ. ಅಧಿಕೃತ ಇ-ತ್ಯಾಜ್ಯ ಕೇಂದ್ರಕ್ಕೆ ನೀಡಿ.",
        }.get(
            lang,
            "Do not crush, burn, or throw in regular household bins. "
            "Tape battery terminals and drop off at an authorized e-waste collection center.",
        )
    elif cat == WasteCategory.hazardous and not safety:
        safety = {
            "te": "పిల్లలకు మరియు వేడికి దూరంగా మూసి ఉంచండి. రసాయనాలు లేదా మందులను ఎప్పుడూ డ్రెయిన్‌లో పోయవద్దు.",
            "hi": "बच्चों और गर्मी से दूर सीलबंद रखें। रसायन या दवाएं कभी नाली में न बहाएं।",
            "ta": "குழந்தைகள் மற்றும் வெப்பத்திலிருந்து விலக்கி மூடி வைக்கவும். ரசாயனங்களை வடிகாலில் ஊற்ற வேண்டாம்.",
            "kn": "ಮಕ್ಕಳಿಂದ ಮತ್ತು ಶಾಖದಿಂದ ದೂರವಾಗಿ ಮುಚ್ಚಿ ಇಡಿ. ರಾಸಾಯನಿಕಗಳನ್ನು ಚರಂಡಿಗೆ ಸುರಿಯಬೇಡಿ.",
        }.get(
            lang,
            "Keep sealed away from children and heat. Never pour chemicals or medicines down drains.",
        )

    conf_raw = raw.get("confidence", 0.75)
    try:
        conf = max(0.0, min(1.0, float(conf_raw)))
    except (TypeError, ValueError):
        conf = 0.75
    # Temperature-scaled calibration (identity unless CONFIDENCE_TEMPERATURE is set)
    conf = calibrate_confidence(conf)
    uncertainty = uncertainty_fields(conf)

    # Optional normalized bounding box [x1, y1, x2, y2] in 0..100 percentages
    bbox: list[float] | None = None
    raw_bbox = raw.get("bbox")
    if isinstance(raw_bbox, (list, tuple)) and len(raw_bbox) == 4:
        try:
            vals = [max(0.0, min(100.0, float(v))) for v in raw_bbox]
            if vals[2] > vals[0] + 2 and vals[3] > vals[1] + 2:
                bbox = [round(v, 1) for v in vals]
        except (TypeError, ValueError):
            bbox = None

    # Optional normalized point [x, y] directly ON the item (0..100%)
    point: list[float] | None = None
    raw_pt = raw.get("point")
    if isinstance(raw_pt, (list, tuple)) and len(raw_pt) == 2:
        try:
            px, py = max(2.0, min(98.0, float(raw_pt[0]))), max(2.0, min(98.0, float(raw_pt[1])))
            point = [round(px, 1), round(py, 1)]
        except (TypeError, ValueError):
            point = None
    if point is None and bbox is not None:
        point = [round((bbox[0] + bbox[2]) / 2, 1), round((bbox[1] + bbox[3]) / 2, 1)]

    # Optional normalized polygon mask [[x%, y%], ...] for exact pixel cutouts in browser
    polygon: list[list[float]] | None = None
    raw_poly = raw.get("polygon")
    if isinstance(raw_poly, list) and len(raw_poly) >= 3:
        cleaned: list[list[float]] = []
        for pt in raw_poly:
            if isinstance(pt, (list, tuple)) and len(pt) == 2:
                try:
                    cleaned.append(
                        [round(max(0.0, min(100.0, float(pt[0]))), 1), round(max(0.0, min(100.0, float(pt[1]))), 1)]
                    )
                except (TypeError, ValueError):
                    continue
        if len(cleaned) >= 3:
            polygon = cleaned
    # Align the mask polygon with its bounding box and drop degenerate masks
    if polygon is not None:
        polygon = snap_polygon_to_bbox(polygon, bbox)

    valid_groups = {"plastic", "metal", "paper", "glass", "organic", "electronic", "hazardous", "other"}
    raw_grp = str(raw.get("material_group") or "").strip().lower()
    mat_group = raw_grp if raw_grp in valid_groups else None
    if not mat_group:
        if cat == WasteCategory.electronic or is_ewaste:
            mat_group = "electronic"
        elif cat == WasteCategory.hazardous:
            mat_group = "hazardous"
        elif cat == WasteCategory.biodegradable:
            mat_group = "organic"
        else:
            m_low = str(raw.get("material") or "").lower()
            for g in ("plastic", "metal", "paper", "glass", "organic"):
                if g in m_low:
                    mat_group = g
                    break
            mat_group = mat_group or "other"

    raw_vt = str(raw.get("visual_type") or "").strip().lower()
    visual_type = raw_vt or None

    return ClassifiedItem(
        item_name=str(raw.get("item_name") or "Unknown item"),
        material=str(raw.get("material") or "mixed"),
        category=cat,
        bin_label=localized_bin_label(cat.value, lang),
        color=meta["color"],
        confidence=round(conf, 2),
        contamination_note=raw.get("contamination_note"),
        explanation=str(raw.get("explanation") or ""),
        disposal_steps=[str(s) for s in (raw.get("disposal_steps") or []) if str(s).strip()],
        recycling_reuse_tips=[
            str(t) for t in (raw.get("recycling_reuse_tips") or []) if str(t).strip()
        ],
        waste_reduction_tip=raw.get("waste_reduction_tip"),
        is_ewaste=is_ewaste,
        safety_warning=str(safety) if safety else None,
        bbox=bbox,
        point=point,
        polygon=polygon,
        material_group=mat_group,
        visual_type=visual_type,
        confidence_level=uncertainty["confidence_level"],
        uncertainty=uncertainty["uncertainty"],
        is_uncertain=uncertainty["is_uncertain"],
        is_unknown=uncertainty["is_unknown"],
    )


def _classification_schema_instructions(lang: str) -> str:
    lang_label = language_name(lang)
    return f"""Respond ONLY with a valid JSON object matching this exact structure (write all user-facing prose values in {lang_label}, keep JSON keys and `category` enum strictly in English):
{{
  "needs_retake": false,
  "retake_message": null,
  "items": [
    {{
      "item_name": "specific name of item",
      "material": "plastic | paper | metal | glass | organic | e-waste | hazardous | mixed",
      "material_group": "plastic | metal | paper | glass | organic | electronic | hazardous | other",
      "visual_type": "plastic_bottle | plastic_bag | trash_bag | paper_bag | wrapper | milk_pouch | plastic_cup | plastic_box | cutlery | bottle_cap | soda_can | tin_can | foil | glass_bottle | ceramic | cardboard | paper | paper_plate | tissue | eggshell | banana | fruit | tea_coffee | leaf | food_scraps | battery | bulb | cable | electronics | syringe | medicine | chemical | other_residual",
      "category": "biodegradable | recyclable | hazardous | electronic | residual",
      "confidence": 0.0 to 1.0,
      "contamination_note": "note if greasy/wet/dirty/damaged, else null",
      "explanation": "clear 2-3 sentence reason why it belongs in this category",
      "disposal_steps": ["step 1", "step 2", "step 3"],
      "recycling_reuse_tips": ["practical tip 1", "practical tip 2"],
      "waste_reduction_tip": "one practical way to generate less of this waste",
      "is_ewaste": false,
      "safety_warning": "required warning for e-waste, batteries, sharp glass, or hazardous items; else null",
      "bbox": [10, 20, 45, 60],
      "point": [27, 40]
    }}
  ]
}}
Rules:
- Use ONLY these 5 categories: biodegradable, recyclable, hazardous, electronic, residual.
- STRICT 5-BIN ACCURACY RULES (never violate these!):
  * `electronic`: batteries (AA/AAA/lithium), chargers, USB cables, bulbs (LED/CFL), PCBs, remotes, phones, earbuds, routers. ALWAYS set `is_ewaste=true` and give a strong `safety_warning`.
  * `hazardous`: expired medicines, syringes/medical waste, paints, thinners, pesticides, acids, bleach, aerosols, mercury thermometers. ALWAYS give a strong `safety_warning`.
  * `biodegradable`: banana/fruit/vegetable peels, food scraps, bread, tea leaves, coffee grounds, eggshells, flowers, leaves, coconut husk.
  * `residual` (NON-RECYCLABLE — DO NOT mark these as recyclable!): multi-layer/foil-lined snack/chips wrappers (Lays, biscuits, candy sachets), single-use plastic cutlery/spoons/forks/straws, styrofoam/thermocol, greasy/oily pizza box bases, laminated paper cups, wet/used tissues, diapers, broken mirrors, ceramic mugs, cigarette butts, worn rubber slippers, dirty/unwashable mixed waste.
  * `recyclable`: ONLY clean, dry rigid PET/HDPE plastic bottles, clean plastic containers/jars/caps, clean washed milk pouches, aluminum/steel cans, clean glass bottles/jars, dry clean paper/cardboard. (Note: broken glass gets a sharp-object `safety_warning`!)
- Keep JSON keys, `category`, `material_group`, and `visual_type` enum values strictly in English.
- Choose `material_group` based strictly on the ACTUAL physical substance (e.g., bread/vegetables/eggshells -> `organic`, NOT paper; brown paper bag -> `paper`, NOT plastic; metal food can -> `metal`, NOT organic; multi-layer chips/snack wrapper -> `plastic` group with `category="residual"`).
- Write item_name, contamination_note, explanation, disposal_steps, recycling_reuse_tips, waste_reduction_tip, safety_warning, and retake_message ENTIRELY in {lang_label} script (no unnecessary English mixing).
- OFF-TOPIC / UNRELATED CHECK: If the user's text input is NOT about a physical waste item, material, recycling, composting, or disposal (for example: celebrities, movies, sports, coding, math, weather, random gibberish), DO NOT invent a waste classification! Instead set `needs_retake=true`, `items=[]`, and set `retake_message` to a polite message in {lang_label} asking them to enter a waste-related item (e.g., plastic bottle, oily pizza box, old battery, vegetable peels).
- Order `items` with the MOST prominent/largest waste item or group FIRST.
- Check contamination carefully (e.g., greasy pizza box base != recyclable; clean lid = recyclable).
- Give material-appropriate disposal steps ONLY — NEVER tell users to "rinse" food scraps, bread, vegetables, paper, batteries, or e-waste (rinsing is only for cleanable recyclable containers like plastic bottles, cans, and glass jars).
- For e-waste/batteries/bulbs/chargers/PCBs, ALWAYS set is_ewaste=true and include a strong safety_warning.
- If image is blurry, too dark, or shows no identifiable waste item, set needs_retake=true with a helpful retake_message and items=[]."""


class WasteService:
    """Handles dynamic Vision + RAG + GenAI workflows for all core features."""

    last_roboflow_status: str = "not_run"

    # Thread-safe TTL response cache + singleflight coalescing so 150+ attendees clicking
    # quick examples or re-scanning the same demo photo share ONE real live AI call (₹0, zero 429s!).
    _CACHE_TTL_SEC = 1800  # 30 minutes
    _CACHE_MAX_ENTRIES = 256
    _cache_lock = threading.Lock()
    _result_cache: dict[str, tuple[float, dict[str, Any]]] = {}
    _inflight: dict[str, threading.Event] = {}

    def _cache_get(self, key: str) -> dict[str, Any] | None:
        now = time.monotonic()
        with self._cache_lock:
            entry = self._result_cache.get(key)
            if not entry:
                return None
            exp, payload = entry
            if now > exp:
                self._result_cache.pop(key, None)
                return None
            return payload

    def _cache_set(self, key: str, payload: dict[str, Any]) -> None:
        now = time.monotonic()
        with self._cache_lock:
            if len(self._result_cache) >= self._CACHE_MAX_ENTRIES:
                # Drop oldest expiring entry cleanly
                oldest_key = min(self._result_cache, key=lambda k: self._result_cache[k][0])
                self._result_cache.pop(oldest_key, None)
            self._result_cache[key] = (now + self._CACHE_TTL_SEC, payload)

    def _run_coalesced(self, key: str, compute_fn):
        """Ensure N simultaneous identical requests fire only 1 real AI call; others share its result."""
        cached = self._cache_get(key)
        if cached is not None:
            return cached

        leader = False
        with self._cache_lock:
            cached = self._result_cache.get(key)
            if cached and time.monotonic() <= cached[0]:
                return cached[1]
            ev = self._inflight.get(key)
            if ev is None:
                ev = threading.Event()
                self._inflight[key] = ev
                leader = True

        if not leader:
            ev.wait(timeout=35.0)
            cached = self._cache_get(key)
            if cached is not None:
                return cached
            # Leader failed or timed out — fall through to compute normally

        try:
            payload = compute_fn()
            if payload and payload.get("items") and not payload.get("needs_retake"):
                self._cache_set(key, payload)
            return payload
        finally:
            if leader:
                with self._cache_lock:
                    done_ev = self._inflight.pop(key, None)
                    if done_ev is not None:
                        done_ev.set()

    def _roboflow_model_candidates(self) -> list[str]:
        raw = settings.roboflow_model_id.strip("/")
        cands: list[str] = []
        if raw:
            cands.append(raw)
            parts = raw.split("/")
            if len(parts) == 3:
                # Serverless REST API expects 2 segments: {project_slug}/{version}
                cands.append(f"{parts[0]}-{parts[1]}/{parts[2]}")
                cands.append(f"{parts[1]}/{parts[2]}")
        for fb in (
            "taco-trash-annotations-in-context/16",
            "waste-segmentation-ob1bs/1",
            "zotbins-taco-segmentation/1",
        ):
            cands.append(fb)
        # Preserve order while deduplicating
        seen: set[str] = set()
        unique: list[str] = []
        for c in cands:
            if c and c not in seen:
                seen.add(c)
                unique.append(c)
        return unique

    def _roboflow_post(
        self, model_id: str, api_key: str, b64_str: str
    ) -> tuple[dict[str, Any] | None, str]:
        """Try Roboflow Serverless payload variants (raw base64 form-urlencoded first, then JSON)."""
        encoded_key = urllib.parse.quote(api_key, safe="")
        attempts = [
            (
                "raw_b64",
                f"https://serverless.roboflow.com/{model_id}?api_key={encoded_key}&confidence=0.28&overlap=0.45&format=json",
                b64_str.encode("utf-8"),
                {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
            ),
            (
                "json_val",
                f"https://serverless.roboflow.com/{model_id}?confidence=0.28&overlap=0.45&format=json",
                json.dumps({"image": {"type": "base64", "value": b64_str}}).encode("utf-8"),
                {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                    "Accept": "application/json",
                },
            ),
            (
                "detect_raw",
                f"https://detect.roboflow.com/{model_id}?api_key={encoded_key}&confidence=28&overlap=45&format=json",
                b64_str.encode("utf-8"),
                {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
            ),
        ]
        last_err = "no_attempt"
        for mode, url, body, headers in attempts:
            try:
                req = urllib.request.Request(url, data=body, headers=headers, method="POST")
                with urllib.request.urlopen(req, timeout=14) as resp:
                    return json.loads(resp.read().decode("utf-8")), f"ok:{mode}:{model_id}"
            except urllib.error.HTTPError as exc:
                raw_snip = ""
                try:
                    raw_snip = exc.read().decode("utf-8", errors="ignore")
                except Exception:
                    pass
                # Never leak API key in status/logs
                if api_key:
                    raw_snip = raw_snip.replace(api_key, "***")
                snip = " ".join(raw_snip.split())[:110]
                last_err = f"http_{exc.code}:{mode}:{model_id}:{snip}"
                logger.warning("Roboflow %s failed (%s)", model_id, last_err)
                # Don't waste time retrying alternate payload formats on 404 (wrong model ID)
                if exc.code == 404:
                    break
            except Exception as exc:
                last_err = f"err:{mode}:{model_id}:{type(exc).__name__}"
                logger.warning("Roboflow %s error: %s", model_id, exc)
        return None, last_err

    def _detect_with_roboflow(self, image_bytes: bytes) -> list[dict[str, Any]]:
        """Optional free Roboflow Serverless instance segmentation (exact pixel polygons, 0 Render RAM)."""
        if not settings.roboflow_configured:
            self.last_roboflow_status = "not_configured"
            return []

        api_key = settings.roboflow_api_key.strip()
        b64_str = base64.b64encode(image_bytes).decode("ascii")
        last_err = "no_predictions"

        for model_id in self._roboflow_model_candidates():
            payload, status = self._roboflow_post(model_id, api_key, b64_str)
            if payload is None:
                last_err = status
                continue

            img_meta = payload.get("image") or {}
            iw = float(img_meta.get("width") or 0)
            ih = float(img_meta.get("height") or 0)
            preds = payload.get("predictions") or []
            if not iw or not ih or not preds:
                last_err = f"empty:{model_id}"
                continue

            results: list[dict[str, Any]] = []
            for p in preds:
                cx = float(p.get("x", 0))
                cy = float(p.get("y", 0))
                pw = float(p.get("width", 0))
                ph = float(p.get("height", 0))
                if pw < 16 or ph < 16:
                    continue
                # Skip tiny noisy micro-blobs (<0.35% of image area) and giant pile-swallowing boxes
                area_pct = (pw * ph) / max(1.0, iw * ih)
                if area_pct < 0.0035 or (len(preds) > 1 and area_pct > 0.58):
                    continue
                x1 = max(0.0, min(100.0, (cx - pw / 2) / iw * 100))
                y1 = max(0.0, min(100.0, (cy - ph / 2) / ih * 100))
                x2 = max(0.0, min(100.0, (cx + pw / 2) / iw * 100))
                y2 = max(0.0, min(100.0, (cy + ph / 2) / ih * 100))
                pt = [
                    round(max(2.0, min(98.0, cx / iw * 100)), 1),
                    round(max(2.0, min(98.0, cy / ih * 100)), 1),
                ]

                raw_pts = p.get("points") or []
                poly: list[list[float]] | None = None
                if isinstance(raw_pts, list) and len(raw_pts) >= 3:
                    poly = [
                        [
                            round(max(0.0, min(100.0, float(qp["x"]) / iw * 100)), 1),
                            round(max(0.0, min(100.0, float(qp["y"]) / ih * 100)), 1),
                        ]
                        for qp in raw_pts
                        if isinstance(qp, dict) and "x" in qp and "y" in qp
                    ]
                    if len(poly) < 3:
                        poly = None

                results.append(
                    {
                        "item_name": str(p.get("class") or "waste item").replace("_", " "),
                        "material": "detected",
                        "condition": "visible in photo",
                        "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                        "point": pt,
                        "polygon": poly,
                        "confidence": round(float(p.get("confidence", 0.7)), 2),
                    }
                )
            if results:
                results = _dedupe_spatial_items(results, iou_thresh=0.45)
                top = results[:10]
                poly_cnt = sum(1 for r in top if r.get("polygon"))
                self.last_roboflow_status = f"{status}:items={len(top)}:poly={poly_cnt}"
                logger.info("Roboflow segmentation succeeded: %s", self.last_roboflow_status)
                return top
            last_err = f"filtered_empty:{model_id}"

        self.last_roboflow_status = f"fallback:{last_err}"
        return []

    def classify_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        filename: str,
        language: str = "en",
        client_id: str = "default-client",
    ) -> ClassificationResponse:
        lang = normalize_language(language)
        lang_label = language_name(lang)
        cache_key = f"img:{lang}:{hashlib.sha256(image_bytes).hexdigest()}"

        def _compute_image() -> dict[str, Any]:
            # Optional Pass 0: Free Roboflow Serverless Instance Segmentation (exact real pixel polygons!)
            return self._compute_image_inner(image_bytes, mime_type, filename, lang, lang_label)

        cached = self._run_coalesced(cache_key, _compute_image)
        if cached.get("early_response") is not None:
            return cached["early_response"]
        return self._persist_and_respond(
            input_type="image",
            input_summary=filename,
            language=lang,
            client_id=client_id,
            items=cached["items"],
            rag_chunks=cached["rag_chunks"],
            model_used=cached["model_used"],
            needs_retake=cached["needs_retake"],
            retake_message=cached["retake_message"],
            image_quality=cached.get("image_quality"),
            quality_warnings=cached.get("quality_warnings") or [],
        )

    def _compute_image_inner(
        self,
        image_bytes: bytes,
        mime_type: str,
        filename: str,
        lang: str,
        lang_label: str,
    ) -> dict[str, Any]:
        # Pass 0a: Image quality validation (blur, low light, resolution, corrupt file)
        img_quality = analyze_image_quality(image_bytes)
        img_warnings = quality_warnings(img_quality)

        # Pass 0b: Optional local YOLO model (detection or instance segmentation)
        yolo_items, yolo_status = yolo_provider.detect(image_bytes)

        # Optional Pass 0c: Free Roboflow Serverless Instance Segmentation (exact real pixel polygons!)
        rf_items = self._detect_with_roboflow(image_bytes)
        if yolo_items:
            # Hybrid fusion: merge YOLO + Roboflow with duplicate suppression
            rf_items = fuse_segmentations(yolo_items, rf_items, iou_threshold=0.45)

        # Pass 1: Live multimodal pixel analysis (works on ANY unseen real-world image + non-waste check!)
        detect_prompt = (
            "Inspect this image carefully and decide FIRST whether it actually shows waste, "
            "recycling, packaging, food scraps, broken/old household items, batteries, bulbs, "
            "e-waste, medical/chemical waste, or a waste-sorting scene.\n"
            "STRICT NON-WASTE CHECK:\n"
            "- If the image is blurry, pitch dark, blank, OR shows an UNRELATED non-waste subject "
            "(for example: a person/selfie/portrait, animal/pet, car/bike/vehicle, building/room, "
            "park/landscape/sky/nature scenery, software/website/dashboard screenshot, text document, "
            "meme/cartoon/logo, or clean non-waste object with no disposal/recycling context), set "
            "`is_waste_related`: false, `needs_retake`: true, `detected`: [], and write "
            f"`retake_message` ENTIRELY in {lang_label} that: "
            "(1) clearly states WHAT the image actually shows (e.g., a website dashboard, a car, a person, a landscape), "
            "(2) explains that it is not a waste/recycling item, and "
            "(3) politely asks the user to upload a waste-related image (such as plastic bottles, food scraps, cardboard, batteries, or e-waste).\n"
            "- If the image IS waste-related, set `is_waste_related`: true, `needs_retake`: false, "
            "`retake_message`: null, and inspect EVERY corner (including inside mixed piles!) to list "
            "ALL DISTINCT visible waste items SEPARATELY (up to 10 items). Do NOT lump everything into "
            "a vague 'mixed waste pile' entry — name specific items like 'Plastic soda bottles', "
            "'Plastic carry bags / covers', 'Multi-layer snack/chips wrappers', 'Single-use plastic cutlery & straws', "
            "'Plastic cups / food containers', 'Banana peel / fruit scraps', 'Aluminum soda can', "
            "'Broken glass bottle', 'AA battery', 'Soiled paper / tissue' accurately!\n"
            "Order them from largest/most dominant in the photo to smallest.\n"
            "- CATEGORY COVERAGE CHECK (VERY IMPORTANT): Before adding multiple plastic items, ALWAYS scan the ENTIRE image for EVERY distinct category present and include at least one representative item for each visible category: "
            "(1) Organic/food waste (banana peel, apple core, eggshells, leftover rice/biryani, vegetable scraps, flowers, leaves), "
            "(2) Electronic/e-waste (AA/AAA/lithium batteries, bulbs, chargers, cables, PCBs), "
            "(3) Glass (bottles, jars, broken glass shards), "
            "(4) Metal (soda cans, tin cans, crumpled foil), "
            "(5) Paper/cardboard (boxes, cartons, paper bags, crumpled paper, newspapers), "
            "(6) Hazardous/medical (syringes, medicines, chemical bottles), "
            "(7) Plastic/foam (bottles, carry bags, snack wrappers, styrofoam trays, cups, cutlery).\n"
            "- IGNORE non-waste background objects and tools (e.g., clean kitchen knives, chopping boards, tables, floors, hands, walls, credit watermarks) — identify ONLY actual waste/disposable/recyclable items!\n"
            "- For EACH item, give BOTH:\n"
            "- `point: [x, y]` — integer coordinates (0..100% width, height) placing a dot DIRECTLY ON that exact visible item (e.g., center of the bottle, banana peel, can, bag, glass, battery).\n"
            "- `bbox: [x1, y1, x2, y2]` — a TIGHT bounding box (0..100%) around ONE representative visible example of that item (typically 10-35% wide/tall — NEVER draw a giant box around the whole waste pile!).\n"
            "Record exact material and physical condition (clean, dry, wet, greasy, foil-lined, multi-layer, bruised, broken, swollen, rusted).\n"
            'Return ONLY valid JSON: {"is_waste_related": bool, "scene_description": str, '
            '"needs_retake": bool, "retake_message": str|null, '
            '"detected": [{"item_name": str, "material": str, "condition": str, "point": [int, int], "bbox": [int, int, int, int]}]}'
        )
        raw_detect = llm_service.analyze_image(
            image_bytes,
            mime_type,
            detect_prompt,
            system_prompt=(
                "You are an expert computer-vision waste identification & localization system. "
                "Analyze only what is actually visible in the pixels. Separate distinct item types "
                "in mixed piles accurately and never fabricate waste items if the image is unrelated, blurry, or non-waste."
            ),
            max_tokens=620,
            trace_name="vision-detect-items",
        )
        try:
            detect_json = extract_json(raw_detect)
        except ValueError as exc:
            logger.warning("Pass 1 JSON parse failed (%s); retrying via external vision fallback.", exc)
            try:
                raw_detect = llm_service.analyze_image(
                    image_bytes,
                    mime_type,
                    detect_prompt + "\nIMPORTANT: Output ONLY strict valid JSON (max 6 items) with no trailing commas or commentary.",
                    system_prompt="Return ONLY a valid JSON object matching the exact requested schema.",
                    max_tokens=1600,
                    trace_name="vision-detect-items-retry",
                    prefer_fallback=True,
                )
                detect_json = extract_json(raw_detect)
            except Exception as retry_exc:
                if rf_items:
                    logger.warning("Pass 1 fallback failed (%s); continuing with %d Roboflow polygons.", retry_exc, len(rf_items))
                    detect_json = {"is_waste_related": True, "needs_retake": False, "detected": rf_items}
                else:
                    from app.services.llm_service import LLMCallError

                    raise LLMCallError(
                        "The AI vision model returned an unreadable response for this photo. Please tap Try again."
                    ) from retry_exc

        is_waste = detect_json.get("is_waste_related", True)
        if (
            is_waste is False
            or detect_json.get("needs_retake")
            or not detect_json.get("detected")
        ):
            scene = str(detect_json.get("scene_description") or "").strip()
            msg = detect_json.get("retake_message")
            if not msg:
                fallback_by_lang = {
                    "te": (
                        f"ఈ చిత్రంలో '{scene}' కనిపిస్తోంది, ఇది చెత్త లేదా రీసైక్లింగ్ వస్తువు కాదు. "
                        "దయచేసి చెత్త సంబంధిత ఫోటోను (ప్లాస్టిక్ బాటిల్, ఆహార వ్యర్థాలు, కార్డ్‌బోర్డ్, బ్యాటరీ లేదా ఇ-వ్యర్థాలు) అప్‌లోడ్ చేయండి."
                        if scene
                        else "ఈ చిత్రం స్పష్టంగా లేదు లేదా చెత్త వస్తువు కనిపించలేదు. దయచేసి స్పష్టమైన చెత్త సంబంధిత ఫోటోను అప్‌లోడ్ చేయండి."
                    ),
                    "hi": (
                        f"इस छवि में '{scene}' दिखाई दे रहा है, जो कचरा या रीसाइक्लिंग वस्तु नहीं है। "
                        "कृपया कचरे से संबंधित फोटो (प्लास्टिक बोतल, भोजन अपशिष्ट, गत्ता, बैटरी या ई-कचरा) अपलोड करें।"
                        if scene
                        else "छवि स्पष्ट नहीं है या कोई कचरा वस्तु नहीं मिली। कृपया साफ कचरे से संबंधित फोटो अपलोड करें।"
                    ),
                    "ta": (
                        f"இந்தப் படத்தில் '{scene}' தெரிகிறது; இது கழிவு அல்லது மறுசுழற்சி பொருள் அல்ல. "
                        "தயவுசெய்து கழிவு தொடர்பான புகைப்படத்தை (பிளாஸ்டிக் பாட்டில், உணவுக் கழிவு, அட்டை, பேட்டரி) பதிவேற்றவும்."
                        if scene
                        else "படம் தெளிவாக இல்லை அல்லது கழிவுப் பொருள் எதுவும் இல்லை. தயவுசெய்து தெளிவான கழிவுப் படத்தை பதிவேற்றவும்."
                    ),
                    "kn": (
                        f"ಈ ಚಿತ್ರದಲ್ಲಿ '{scene}' ಕಾಣುತ್ತಿದೆ; ಇದು ಕಸ ಅಥವಾ ಮರುಬಳಕೆ ವಸ್ತುವಲ್ಲ. "
                        "ದಯವಿಟ್ಟು ಕಸಕ್ಕೆ ಸಂಬಂಧಿಸಿದ ಫೋಟೋವನ್ನು (ಪ್ಲಾಸ್ಟಿಕ್ ಬಾಟಲಿ, ಆಹಾರ ತ್ಯಾಜ್ಯ, ರಟ್ಟು, ಬ್ಯಾಟರಿ) ಅಪ್‌ಲೋಡ್ ಮಾಡಿ."
                        if scene
                        else "ಚಿತ್ರ ಸ್ಪಷ್ಟವಾಗಿಲ್ಲ ಅಥವಾ ಯಾವುದೇ ಕಸದ ವಸ್ತು ಕಾಣಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಸ್ಪಷ್ಟವಾದ ಕಸದ ಫೋಟೋ ಅಪ್‌ಲೋಡ್ ಮಾಡಿ."
                    ),
                }
                msg = fallback_by_lang.get(
                    lang,
                    (
                        f"This image appears to show {scene}, which is not a waste or recycling item. "
                        "Please upload a waste-related photo (e.g., plastic bottle, food scraps, cardboard, battery, or e-waste)."
                        if scene
                        else "The image is unclear or no waste item was found. Please upload a clear waste-related photo."
                    ),
                )
            return {
                "early_response": ClassificationResponse(
                    id=None,
                    input_type="image",
                    input_summary=filename,
                    language=lang,
                    needs_retake=True,
                    retake_message=str(msg),
                    items=[],
                    rag_sources=[],
                    ai_model=settings.groq_vision_model,
                    image_quality=img_quality,
                    quality_warnings=img_warnings,
                    created_at=utcnow(),
                ),
                "items": [],
                "needs_retake": True,
                "image_quality": img_quality,
                "quality_warnings": img_warnings,
            }

        vlm_items = _normalize_coords_to_pct(detect_json.get("detected", [])[:10])
        # Drop vague mega-pile entries when specific distinct items are already detected
        specific_vlm = [vi for vi in vlm_items if not _is_vague_pile_label(vi.get("item_name", ""))]
        if specific_vlm:
            vlm_items = specific_vlm

        if rf_items:
            # HYBRID FUSION: keep Roboflow's pixel-exact polygon masks, BUT ask Vision VLM to verify
            # the TRUE item name & material inside each polygon (TACO labels are often noisy, e.g.,
            # calling a chips packet 'Drink can' or a styrofoam tray 'Aluminium foil'!).
            regions_desc = [
                {
                    "id": i + 1,
                    "bbox_pct": r.get("bbox"),
                    "center_pct": r.get("point"),
                    "rough_hint": r.get("item_name"),
                }
                for i, r in enumerate(rf_items)
            ]
            relabel_prompt = (
                "Look directly at the actual pixels inside each numbered bounding box `[x1, y1, x2, y2]` "
                "(0..100% of image width/height) and identify the TRUE waste object shown there.\n"
                "Do NOT blindly trust `rough_hint` — TACO segmentation models often mislabel snack packets as "
                "'Drink can' and white styrofoam trays as 'Aluminium foil' or 'Plastic film'!\n"
                f"Regions:\n{json.dumps(regions_desc)}\n\n"
                "For each region ID:\n"
                "- Return the accurate short English `item_name` (e.g., 'Chips / snack wrapper', 'White styrofoam food tray', 'Plastic carry bag', 'Clear plastic bottle', 'Leftover rice / food scraps').\n"
                "- Return exact `material` (plastic, paper, metal, glass, organic, e-waste, hazardous, mixed).\n"
                "- Return `material_group` strictly from: plastic | metal | paper | glass | organic | electronic | hazardous | other.\n"
                "- Return `category_hint` strictly from: biodegradable | recyclable | hazardous | electronic | residual.\n"
                "  * Food-stained/greasy styrofoam, bowls, trays, chips/snack wrappers, cutlery, straws -> `residual`.\n"
                "  * Snack/chips wrappers with shiny inner foil -> `material_group`: 'plastic' (NOT metal!).\n"
                "  * Clean dry rigid plastic bottles, metal cans, glass bottles, clean dry paper/cardboard -> `recyclable`.\n"
                "- Return brief `condition` (clean, dry, food-stained, greasy, dirty, crushed, foil-lined, multi-layer).\n"
                "- Set `skip: true` ONLY if the box shows background ground/dirt, a living animal (bird/person/pet), or a clean tool (knife/table).\n"
                'Return ONLY valid JSON: {"regions": [{"id": int, "item_name": str, "material": str, "material_group": str, "category_hint": str, "condition": str, "skip": bool}]}'
            )
            try:
                raw_relabel = llm_service.analyze_image(
                    image_bytes,
                    mime_type,
                    relabel_prompt,
                    system_prompt=(
                        "You are a precise computer-vision verification expert. Trust ONLY the actual pixels "
                        "inside each box coordinates, check visible grease/food stains carefully, and never trust noisy rough hints."
                    ),
                    max_tokens=560,
                    trace_name="vision-relabel-polygons",
                )
                relabel_map = {
                    int(row["id"]): row
                    for row in (extract_json(raw_relabel).get("regions") or [])
                    if isinstance(row, dict) and str(row.get("id", "")).isdigit()
                }
            except Exception as exc:
                logger.warning("Polygon relabel skipped (keeping original labels): %s", exc)
                relabel_map = {}

            valid_groups = {"plastic", "metal", "paper", "glass", "organic", "electronic", "hazardous", "other"}
            valid_cats = {"biodegradable", "recyclable", "hazardous", "electronic", "residual"}
            fused_items: list[dict[str, Any]] = []
            for i, r in enumerate(rf_items):
                info = relabel_map.get(i + 1)
                if info and _classify_schema_check_skip(info.get("skip")):
                    continue
                if info:
                    new_name = str(info.get("item_name") or "").strip()
                    new_mat = str(info.get("material") or "").strip()
                    new_cond = str(info.get("condition") or "").strip()
                    new_grp = str(info.get("material_group") or "").strip().lower()
                    new_cat = str(info.get("category_hint") or "").strip().lower()
                    if new_name:
                        r["item_name"] = new_name
                    if new_mat:
                        r["material"] = new_mat
                    if new_cond:
                        r["condition"] = new_cond
                    if new_grp in valid_groups:
                        r["material_group"] = new_grp
                    if new_cat in valid_cats:
                        r["category_hint"] = new_cat
                fused_items.append(r)

            fused_items = _normalize_coords_to_pct(fused_items) if fused_items else []
            # Drop vague mega-pile boxes (e.g., "Mixed waste bag contents") when specific items exist!
            specific_fused = [f for f in fused_items if not _is_vague_pile_label(f.get("item_name", ""))]
            if specific_fused:
                fused_items = specific_fused
            # Re-run merge cleanly against non-vague polygons so real items aren't blocked by a giant pile box!
            for vi in vlm_items:
                if len(fused_items) >= 12:
                    break
                v_name = str(vi.get("item_name") or "").strip().lower()
                v_mat = str(vi.get("material") or "").strip().lower()
                if not v_name:
                    continue
                same_name_exists = any(
                    str(f.get("item_name") or "").strip().lower() == v_name
                    for f in fused_items
                )
                if same_name_exists:
                    continue
                overlaps_existing = any(
                    (
                        _bbox_iou(vi.get("bbox"), f.get("bbox"))
                        > (0.52 if v_mat and v_mat != str(f.get("material") or "").strip().lower() else 0.35)
                    )
                    or _point_in_bbox(vi.get("point"), f.get("bbox"))
                    for f in fused_items
                )
                if not overlaps_existing:
                    merged = dict(vi)
                    merged.setdefault("confidence", 0.72)
                    fused_items.append(merged)

            detected_list = fused_items if fused_items else vlm_items
        else:
            detected_list = vlm_items
        rag_query = " ".join(
            f"{d.get('item_name', '')} {d.get('material', '')} {d.get('condition', '')}"
            for d in detected_list
        )
        rag_chunks = rag_service.search(rag_query, language=lang)

        # Pass 2: RAG-grounded 5-category classification & multilingual disposal guidance
        # Strip heavy `polygon` arrays and attach stable integer `id`s so reordering NEVER scrambles dots/boxes!
        prompt_detected = [
            {"id": i + 1, **{k: v for k, v in d.items() if k != "polygon"}}
            for i, d in enumerate(detected_list)
        ]
        classify_prompt = (
            f"Detected items from user's uploaded photo (preserve EVERY item with its exact integer `id` as its own entry in `items` — NEVER drop or merge IDs):\n{prompt_detected}\n\n"
            f"Grounded waste & safety rules (RAG):\n{_format_rag_context(rag_chunks)}\n\n"
            f"Keep each item's explanation concise (1-2 sentences), disposal_steps short (2-3 steps), and recycling_reuse_tips practical (1-2 tips) so ALL detected items fit cleanly in JSON. "
            f"Include the matching integer `id` field on every object in `items`. "
            f"If an item is brand new/not directly mentioned in the rules above, apply the closest "
            f"category, contamination, and safety principles faithfully. Write output prose in {lang_label}.\n\n"
            f"{_classification_schema_instructions(lang)}"
        )
        raw_cls = llm_service.chat_text(
            [
                {
                    "role": "system",
                    "content": "You are EcoLens AI, a precise, safety-first waste segregation expert.",
                },
                {"role": "user", "content": classify_prompt},
            ],
            json_mode=True,
            max_tokens=2800,
            trace_name="rag-classify-image",
        )
        try:
            cls_json = extract_json(raw_cls)
        except ValueError as exc:
            logger.warning("Pass 2 JSON parse failed (%s); retrying once concisely.", exc)
            try:
                raw_cls = llm_service.chat_text(
                    [
                        {
                            "role": "system",
                            "content": "You are EcoLens AI. Return ONLY valid compact JSON with no markdown fences.",
                        },
                        {
                            "role": "user",
                            "content": classify_prompt
                            + "\nCRITICAL: Keep every string very short (1 sentence max) so the ENTIRE JSON closes cleanly.",
                        },
                    ],
                    json_mode=True,
                    max_tokens=3200,
                    trace_name="rag-classify-image-retry",
                )
                cls_json = extract_json(raw_cls)
            except ValueError as retry_exc:
                from app.services.llm_service import LLMCallError

                raise LLMCallError(
                    "The AI response got cut off while classifying multiple items. Please tap Try again."
                ) from retry_exc
        raw_items = [it for it in (cls_json.get("items") or []) if isinstance(it, dict)]
        # Backfill polygon/bbox/point/material_group by matching stable `id` (falls back to list index if id missing!)
        for idx, it in enumerate(raw_items):
            eng_hint = ""
            d = None
            raw_id = it.get("id")
            if raw_id is not None and str(raw_id).strip().isdigit():
                pos = int(str(raw_id).strip()) - 1
                if 0 <= pos < len(detected_list):
                    d = detected_list[pos]
            if d is None and idx < len(detected_list):
                d = detected_list[idx]
            if d is not None:
                eng_hint = f"{d.get('item_name', '')} {d.get('material', '')}"
                if d.get("material_group") and not it.get("material_group"):
                    it["material_group"] = d["material_group"]
                if d.get("category_hint") and d["category_hint"] in {
                    "biodegradable", "recyclable", "hazardous", "electronic", "residual"
                }:
                    # Prefer pixel-verified category hint from Vision VLM when Pass 2 guesses differently on stains
                    if str(it.get("category") or "").lower() == "recyclable" and d["category_hint"] == "residual":
                        it["category"] = "residual"
                if d.get("polygon"):
                    # Keep exact Roboflow geometry so polygons, boxes & dots align 1:1 with the photo
                    it["polygon"] = d["polygon"]
                # ALWAYS prefer pixel-grounded Vision/Roboflow coords over Pass 2 text-only LLM echoes
                if d.get("bbox"):
                    it["bbox"] = d["bbox"]
                if d.get("point"):
                    it["point"] = d["point"]
            _apply_strict_bin_override(it, eng_hint, lang)
        items = [_build_classified_item(it, lang) for it in raw_items]
        # Remove duplicate non-polygon LLM text entries, but keep EVERY distinct spatial polygon instance!
        seen_names: set[str] = set()
        deduped_items: list[ClassifiedItem] = []
        for it in items:
            if it.polygon and len(it.polygon) >= 3:
                deduped_items.append(it)
                continue
            key = it.item_name.strip().lower()
            if key and key not in seen_names:
                seen_names.add(key)
                deduped_items.append(it)
        items = deduped_items

        model_label = f"{settings.groq_vision_model} + {settings.groq_model}"
        if yolo_items:
            model_label = f"yolo + roboflow + {model_label}"
        return {
            "items": items,
            "rag_chunks": rag_chunks,
            "model_used": model_label,
            "needs_retake": bool(cls_json.get("needs_retake", False)),
            "retake_message": cls_json.get("retake_message"),
            "image_quality": img_quality,
            "quality_warnings": img_warnings,
        }

    def classify_text(
        self,
        text: str,
        language: str = "en",
        client_id: str = "default-client",
    ) -> ClassificationResponse:
        lang = normalize_language(language)
        lang_label = language_name(lang)
        norm_text = " ".join(text.strip().lower().split())
        cache_key = f"txt:{lang}:{norm_text}"

        def _compute_text() -> dict[str, Any]:
            rag_chunks = rag_service.search(text, language=lang)
            prompt = (
                f"User described waste item(s): \"{text}\"\n\n"
                f"Grounded waste & safety rules (RAG):\n{_format_rag_context(rag_chunks)}\n\n"
                f"Classify accurately using the closest category and safety rules even if the item is novel. "
                f"Write all prose values in {lang_label}.\n\n"
                f"{_classification_schema_instructions(lang)}"
            )
            raw = llm_service.chat_text(
                [
                    {
                        "role": "system",
                        "content": "You are EcoLens AI, a precise, safety-first waste segregation expert.",
                    },
                    {"role": "user", "content": prompt},
                ],
                json_mode=True,
                trace_name="rag-classify-text",
            )
            data = extract_json(raw)
            raw_items = data.get("items") or []
            for it in raw_items:
                _apply_strict_bin_override(it, text, lang)
            items = [_build_classified_item(it, lang) for it in raw_items]
            # Remove duplicate item entries (keeps highest-order distinct item cleanly)
            seen_names: set[str] = set()
            deduped_items: list[ClassifiedItem] = []
            for it in items:
                key = it.item_name.strip().lower()
                if key and key not in seen_names:
                    seen_names.add(key)
                    deduped_items.append(it)
            return {
                "items": deduped_items,
                "rag_chunks": rag_chunks,
                "model_used": settings.groq_model,
                "needs_retake": bool(data.get("needs_retake", False)),
                "retake_message": data.get("retake_message"),
            }

        cached = self._run_coalesced(cache_key, _compute_text)
        return self._persist_and_respond(
            input_type="text",
            input_summary=text,
            language=lang,
            client_id=client_id,
            items=cached["items"],
            rag_chunks=cached["rag_chunks"],
            model_used=cached["model_used"],
            needs_retake=cached["needs_retake"],
            retake_message=cached["retake_message"],
        )

    def _persist_and_respond(
        self,
        *,
        input_type: str,
        input_summary: str,
        language: str,
        client_id: str,
        items: list[ClassifiedItem],
        rag_chunks: list[dict[str, Any]],
        model_used: str,
        needs_retake: bool = False,
        retake_message: str | None = None,
        image_quality: dict[str, Any] | None = None,
        quality_warnings: list[str] | None = None,
    ) -> ClassificationResponse:
        now = utcnow()
        sources = _to_rag_sources(rag_chunks)
        record_id = None
        if items:
            first = items[0]
            record_id = db.save_classification(
                {
                    "client_id": client_id,
                    "input_type": input_type,
                    "input_summary": input_summary[:200],
                    "item_name": ", ".join(it.item_name for it in items)[:180],
                    "material": first.material,
                    "primary_category": first.category.value,
                    "bin_label": first.bin_label,
                    "color": first.color,
                    "confidence": first.confidence,
                    "explanation": first.explanation,
                    "disposal_steps": first.disposal_steps,
                    "reuse_tips": first.recycling_reuse_tips,
                    "safety_warning": first.safety_warning,
                    "items": [it.model_dump(mode="json") for it in items],
                    "rag_sources": [s.model_dump() for s in sources],
                    "language": language,
                    "ai_model": model_used,
                    "image_quality": image_quality,
                    "quality_warnings": quality_warnings or [],
                    "created_at": now,
                }
            )
        return ClassificationResponse(
            id=record_id,
            input_type=input_type,  # type: ignore[arg-type]
            input_summary=input_summary,
            language=language,
            needs_retake=needs_retake,
            retake_message=retake_message,
            items=items,
            rag_sources=sources,
            ai_model=model_used,
            image_quality=image_quality,
            quality_warnings=quality_warnings or [],
            created_at=now,
        )

    # --- Feature #9: Home Composting Generator ---

    def generate_composting_guide(
        self, waste_types: list[str], living_space: str, language: str = "en"
    ) -> dict[str, Any]:
        lang = normalize_language(language)
        lang_label = language_name(lang)
        chunks = rag_service.search(f"home composting {living_space} {' '.join(waste_types)}")
        prompt = (
            f"Create a tailored home composting plan for a {living_space} using these waste items: {waste_types}.\n"
            f"Reference rules:\n{_format_rag_context(chunks)}\n\n"
            f"OFF-TOPIC CHECK: If the entered waste items are clearly NOT related to organic waste/composting/food/garden "
            f"(e.g., movies, coding, sports, gibberish), return ONLY JSON: "
            f'{{"off_topic": true, "message": "polite redirect message in {lang_label} asking for organic waste items like vegetable peels or dry leaves"}}.\n'
            f"Otherwise return ONLY valid JSON with all prose in {lang_label}:\n"
            '{"title": str, "recommended_method": str, "estimated_days": str, '
            '"greens_browns_ratio": str, "materials_needed": [str], "steps": [str], '
            '"avoid_items": [str], "troubleshooting": [{"problem": str, "fix": str}]}'
        )
        raw = llm_service.chat_text(
            [{"role": "user", "content": prompt}],
            json_mode=True,
            max_tokens=2200,
            trace_name="composting-guide",
        )
        result = extract_json(raw)
        result["rag_sources"] = [s.model_dump() for s in _to_rag_sources(chunks)]
        result["language"] = lang
        return result

    # --- Feature #10: Creative Reuse / DIY Upcycling ---

    def generate_reuse_ideas(
        self, item: str, skill_level: str = "easy", language: str = "en"
    ) -> dict[str, Any]:
        lang = normalize_language(language)
        lang_label = language_name(lang)
        chunks = rag_service.search(f"creative reuse DIY upcycling {item}")
        prompt = (
            f"Suggest 4 creative, safe, practical DIY reuse/upcycling ideas for '{item}' at '{skill_level}' difficulty.\n"
            f"Reference rules:\n{_format_rag_context(chunks)}\n\n"
            f"OFF-TOPIC CHECK: If '{item}' is NOT a household item/material that can be reused or upcycled "
            f"(e.g., movies, celebrities, coding, sports, random gibberish), return ONLY JSON: "
            f'{{"off_topic": true, "message": "polite message in {lang_label} asking for a reusable household item like plastic bottles, glass jars, or cardboard boxes"}}.\n'
            f"Otherwise return ONLY valid JSON with all prose in {lang_label}:\n"
            '{"item": str, "ideas": [{"title": str, "difficulty": "easy|medium|hard", '
            '"time_needed": str, "materials_needed": [str], "steps": [str], "impact_note": str}]}'
        )
        raw = llm_service.chat_text(
            [{"role": "user", "content": prompt}],
            json_mode=True,
            max_tokens=2200,
            trace_name="reuse-ideas",
        )
        result = extract_json(raw)
        result["rag_sources"] = [s.model_dump() for s in _to_rag_sources(chunks)]
        result["language"] = lang
        return result

    # --- Feature #15: Household Waste Management Plan ---

    def generate_household_plan(
        self,
        household_size: int,
        living_space: str,
        challenges: list[str],
        has_compost_interest: bool,
        language: str = "en",
        client_id: str = "default-client",
    ) -> dict[str, Any]:
        lang = normalize_language(language)
        lang_label = language_name(lang)
        chunks = rag_service.search(f"household waste segregation bins composting {living_space}")
        prompt = (
            f"Create a practical household waste management plan:\n"
            f"- Size: {household_size} people\n- Space: {living_space}\n"
            f"- Challenges: {challenges or ['general segregation']}\n"
            f"- Composting interest: {has_compost_interest}\n"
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
        plan = extract_json(raw)
        plan_id = db.save_plan(
            {
                "client_id": client_id,
                "household_size": household_size,
                "living_space": living_space,
                "language": lang,
                "plan_json": plan,
            }
        )
        return {"id": plan_id, "language": lang, "plan": plan, "rag_sources": [s.model_dump() for s in _to_rag_sources(chunks)]}

    # --- Feature #12: AI Insight for Daily/Weekly Summary ---

    def summarize_activity_tip(self, stats: dict[str, Any], language: str = "en") -> str | None:
        if not settings.groq_configured or stats.get("total_items", 0) == 0:
            return None
        lang_label = language_name(language)
        try:
            prompt = (
                f"Given these {stats['period']} waste tracking stats: "
                f"total={stats['total_items']}, diversion_rate={stats['diversion_rate']}%, "
                f"counts={stats['category_counts']}.\n"
                f"Write ONE encouraging, actionable 2-sentence tip in {lang_label} to improve segregation and cut waste."
            )
            return llm_service.chat_text(
                [{"role": "user", "content": prompt}],
                max_tokens=180,
                temperature=0.4,
                trace_name="summary-tip",
            )
        except Exception as exc:
            logger.debug("Summary tip skipped: %s", exc)
            return None

    # --- Feature #13: Awareness Poster Structured Content ---

    def generate_poster(
        self, topic: str, audience: str = "households", language: str = "en", client_id: str = "default-client"
    ) -> dict[str, Any]:
        lang = normalize_language(language)
        lang_label = language_name(lang)
        chunks = rag_service.search(topic)
        prompt = (
            f"Create punchy, clean waste-awareness poster copy on '{topic}' for '{audience}'.\n"
            f"Reference rules:\n{_format_rag_context(chunks)}\n\n"
            f"OFF-TOPIC CHECK: If '{topic}' is completely unrelated to waste, recycling, cleanliness, composting, e-waste, "
            f"or sustainability, return ONLY JSON: "
            f'{{"off_topic": true, "message": "polite message in {lang_label} asking for a waste or environment awareness topic"}}.\n'
            f"Otherwise return ONLY valid JSON with all text in {lang_label} (short scannable lines suitable for a poster):\n"
            '{"headline": str, "subtitle": str, "badge_text": str, '
            '"do_list": [str, str, str], "dont_list": [str, str, str], '
            '"key_stat": str, "cta": str, "theme": "emerald|ocean|amber|coral"}'
        )
        raw = llm_service.chat_text(
            [{"role": "user", "content": prompt}],
            json_mode=True,
            trace_name="awareness-poster",
        )
        poster = extract_json(raw)
        if poster.get("off_topic"):
            return {"off_topic": True, "message": poster.get("message"), "language": lang}
        poster_id = db.save_poster(
            {
                "client_id": client_id,
                "topic": topic,
                "language": lang,
                "poster_data": poster,
            }
        )
        return {"id": poster_id, "topic": topic, "language": lang, "poster": poster}

    # --- Feature #16: Educational Quiz Generator ---

    def generate_quiz(
        self,
        topic: str,
        difficulty: str,
        num_questions: int,
        language: str = "en",
        client_id: str = "default-client",
    ) -> dict[str, Any]:
        lang = normalize_language(language)
        lang_label = language_name(lang)
        chunks = rag_service.search(f"quiz recycling waste {topic}")
        prompt = (
            f"Generate {num_questions} engaging multiple-choice questions on '{topic}' "
            f"at '{difficulty}' difficulty.\n"
            f"Reference rules:\n{_format_rag_context(chunks)}\n\n"
            f"OFF-TOPIC CHECK: If '{topic}' is completely unrelated to waste management, recycling, composting, "
            f"pollution, e-waste, or environment, return ONLY JSON: "
            f'{{"off_topic": true, "message": "polite message in {lang_label} asking for a waste or recycling quiz topic"}}.\n'
            f"Otherwise return ONLY valid JSON with all prose in {lang_label}:\n"
            '{"title": str, "questions": [{"id": 1, "question": str, '
            '"options": [str, str, str, str], "correct_index": 0, "explanation": str}]}'
        )
        raw = llm_service.chat_text(
            [{"role": "user", "content": prompt}],
            json_mode=True,
            max_tokens=2400,
            trace_name="quiz-generate",
        )
        data = extract_json(raw)
        if data.get("off_topic"):
            return {"off_topic": True, "message": data.get("message"), "language": lang}
        questions = data.get("questions") or []
        for idx, q in enumerate(questions, start=1):
            q["id"] = idx
        quiz_id = db.save_quiz_bundle(
            {
                "client_id": client_id,
                "title": data.get("title") or f"{topic.title()} Quiz",
                "topic": topic,
                "difficulty": difficulty,
                "language": lang,
                "questions": questions,
            }
        )
        # Strip answer keys before sending to frontend!
        public_questions = [
            {"id": q["id"], "question": q.get("question", ""), "options": q.get("options", [])}
            for q in questions
        ]
        return {
            "quiz_id": quiz_id,
            "title": data.get("title") or f"{topic.title()} Quiz",
            "topic": topic,
            "difficulty": difficulty,
            "language": lang,
            "questions": public_questions,
        }


waste_service = WasteService()
