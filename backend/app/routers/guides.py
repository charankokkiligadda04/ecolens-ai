"""Material & E-Waste Reference Guides routes (#7, #8)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.config import CATEGORY_META
from app.services.rag_service import rag_service

router = APIRouter(prefix="/api/guides", tags=["Material Guides"])


@router.get("")
async def list_guides() -> dict:
    return {
        "categories": CATEGORY_META,
        "guides": rag_service.list_guides(),
    }


@router.get("/{material}")
async def get_guide(material: str) -> dict:
    guide = rag_service.get_guide(material)
    if guide is None:
        raise HTTPException(
            status_code=404,
            detail=f"No guide found for '{material}'. Try: plastic, paper, metal, glass, organic, or electronic.",
        )
    return guide
