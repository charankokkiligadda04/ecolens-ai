"""Sustainability tools: home composting (#9), creative reuse (#10), household plans (#15)."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.db import db
from app.schemas import CompostRequest, HouseholdPlanRequest, ReuseRequest
from app.services.waste_service import waste_service

router = APIRouter(prefix="/api", tags=["Sustainability Tools"])


@router.post("/composting")
async def generate_composting(payload: CompostRequest) -> dict:
    return waste_service.generate_composting_guide(
        waste_types=payload.waste_types,
        living_space=payload.living_space,
        language=payload.language,
    )


@router.post("/reuse")
async def generate_reuse(payload: ReuseRequest) -> dict:
    return waste_service.generate_reuse_ideas(
        item=payload.item.strip(),
        skill_level=payload.skill_level,
        language=payload.language,
    )


@router.post("/plans/household")
async def create_household_plan(payload: HouseholdPlanRequest) -> dict:
    return waste_service.generate_household_plan(
        household_size=payload.household_size,
        living_space=payload.living_space,
        challenges=payload.primary_waste_challenges,
        has_compost_interest=payload.has_compost_interest,
        language=payload.language,
        client_id=payload.client_id,
    )


@router.get("/plans")
async def list_household_plans(
    client_id: str = Query("default-client"),
    limit: int = Query(10, ge=1, le=50),
) -> dict:
    return {"plans": db.list_plans(client_id=client_id, limit=limit)}
