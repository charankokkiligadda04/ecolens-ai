"""Durable workflow for household waste management plan generation.

Workflow code stays deterministic. Network, database, and LLM calls live in
the activities module only.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    import activities


@workflow.defn
class HouseholdPlanWorkflow:
    @workflow.run
    async def run(self, request: dict[str, Any]) -> dict[str, Any]:
        household_size = int(request.get("household_size") or 4)
        living_space = str(request.get("living_space") or "apartment")
        language = str(request.get("language") or "en")
        query = str(
            request.get("query")
            or f"household waste segregation bins composting {living_space}"
        )

        rag = await workflow.execute_activity(
            activities.search_waste_rules,
            query,
            start_to_close_timeout=timedelta(seconds=60),
            retry_policy=RetryPolicy(maximum_attempts=5),
        )
        draft = await workflow.execute_activity(
            activities.generate_plan_text,
            {
                "household_size": household_size,
                "living_space": living_space,
                "challenges": list(request.get("challenges") or []),
                "has_compost_interest": bool(request.get("has_compost_interest", False)),
                "language": language,
                "chunks": rag.get("chunks") or [],
            },
            start_to_close_timeout=timedelta(seconds=120),
            retry_policy=RetryPolicy(maximum_attempts=5),
        )
        parsed = await workflow.execute_activity(
            activities.parse_plan,
            draft["raw"],
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(maximum_attempts=5),
        )
        saved = await workflow.execute_activity(
            activities.save_household_plan,
            {
                "client_id": str(request.get("client_id") or "default-client"),
                "household_size": household_size,
                "living_space": living_space,
                "language": draft.get("language") or language,
                "plan": parsed.get("plan") or {},
            },
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(maximum_attempts=5),
        )
        return {
            "id": saved.get("plan_id"),
            "language": draft.get("language") or language,
            "plan": parsed.get("plan") or {},
            "chunks": rag.get("chunks") or [],
        }
