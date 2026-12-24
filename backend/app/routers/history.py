"""Classification history (#11) & daily/weekly waste summaries (#12) — private per user."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import db
from app.routers.auth import require_user, user_scope_id
from app.services.waste_service import waste_service

router = APIRouter(prefix="/api", tags=["History & Insights"])


@router.get("/history")
async def get_history(
    category: str | None = Query(None),
    search: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    user: dict = Depends(require_user),
) -> dict:
    items = db.list_classifications(
        client_id=user_scope_id(user),
        category=category or None,
        search=search or None,
        limit=limit,
    )
    return {"count": len(items), "items": items}


@router.delete("/history/{record_id}")
async def delete_history_item(
    record_id: str,
    user: dict = Depends(require_user),
) -> dict:
    deleted = db.delete_classification(record_id, user_scope_id(user))
    if not deleted:
        raise HTTPException(status_code=404, detail="History item not found.")
    return {"deleted": True, "id": record_id}


@router.get("/summary")
async def get_summary(
    period: Literal["daily", "weekly"] = Query("weekly"),
    language: str = Query("en"),
    user: dict = Depends(require_user),
) -> dict:
    stats = db.get_summary_stats(client_id=user_scope_id(user), period=period)
    stats["ai_tip"] = waste_service.summarize_activity_tip(stats, language=language)
    return stats
