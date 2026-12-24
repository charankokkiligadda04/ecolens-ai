"""Sustainability tools: composting (#9), creative reuse (#10), household plans (#15) — auth required."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.db import db
from app.routers.auth import require_user, user_scope_id
from app.schemas import CompostRequest, HouseholdPlanRequest, ReuseRequest
from app.services.waste_service import waste_service

router = APIRouter(prefix="/api", tags=["Sustainability Tools"])


@router.post("/composting")
async def generate_composting(
    payload: CompostRequest,
    user: dict = Depends(require_user),
) -> dict:
    return waste_service.generate_composting_guide(
        waste_types=payload.waste_types,
        living_space=payload.living_space,
        language=payload.language,
    )


@router.post("/reuse")
async def generate_reuse(
    payload: ReuseRequest,
    user: dict = Depends(require_user),
) -> dict:
    return waste_service.generate_reuse_ideas(
        item=payload.item.strip(),
        skill_level=payload.skill_level,
        language=payload.language,
    )


@router.post("/plans/household")
async def create_household_plan(
    payload: HouseholdPlanRequest,
    user: dict = Depends(require_user),
) -> dict:
    return waste_service.generate_household_plan(
        household_size=payload.household_size,
        living_space=payload.living_space,
        challenges=payload.primary_waste_challenges,
        has_compost_interest=payload.has_compost_interest,
        language=payload.language,
        client_id=user_scope_id(user),
    )


@router.get("/plans")
async def list_household_plans(
    limit: int = Query(10, ge=1, le=50),
    user: dict = Depends(require_user),
) -> dict:
    return {"plans": db.list_plans(client_id=user_scope_id(user), limit=limit)}
