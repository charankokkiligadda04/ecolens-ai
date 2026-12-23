"""Classification history (#11) & daily/weekly waste summaries (#12)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from app.db import db
from app.services.waste_service import waste_service

router = APIRouter(prefix="/api", tags=["History & Insights"])


@router.get("/history")
async def get_history(
    client_id: str = Query("default-client"),
    category: str | None = Query(None),
    search: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
) -> dict:
    items = db.list_classifications(
        client_id=client_id,
        category=category or None,
        search=search or None,
        limit=limit,
    )
    return {"count": len(items), "items": items}


@router.delete("/history/{record_id}")
async def delete_history_item(
    record_id: str,
    client_id: str = Query("default-client"),
) -> dict:
    deleted = db.delete_classification(record_id, client_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="History item not found.")
    return {"deleted": True, "id": record_id}


@router.get("/summary")
async def get_summary(
    client_id: str = Query("default-client"),
    period: Literal["daily", "weekly"] = Query("weekly"),
    language: str = Query("en"),
) -> dict:
    stats = db.get_summary_stats(client_id=client_id, period=period)
    stats["ai_tip"] = waste_service.summarize_activity_tip(stats, language=language)
    return stats
