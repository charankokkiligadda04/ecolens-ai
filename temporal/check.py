"""Isolated retry check for HouseholdPlanWorkflow.

Runs the real workflow against a local dev server with stand-in activities
only. No real service calls, no account, no database, no LLM.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

try:
    import temporalio  # noqa: F401
except ImportError:
    _venv_dir = Path(__file__).resolve().parent.parent / "backend" / ".venv"
    _venv_python = _venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if (
        os.path.normcase(os.path.abspath(sys.prefix))
        != os.path.normcase(os.path.abspath(str(_venv_dir)))
        and _venv_python.is_file()
        and os.environ.get("ECOLENS_TEMPORAL_RELAUNCHED") != "1"
    ):
        _env = {**os.environ, "ECOLENS_TEMPORAL_RELAUNCHED": "1"}
        _cmd = [str(_venv_python), "-B", str(Path(__file__).resolve()), *sys.argv[1:]]
        if os.name == "nt":
            raise SystemExit(subprocess.call(_cmd, env=_env))
        os.execve(_cmd[0], _cmd, _env)
    raise

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Lock

from temporalio import activity
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from workflows import HouseholdPlanWorkflow

TASK_QUEUE = "ecolens-household-plan-check"
_attempts = {"generate_plan_text": 0}
_attempts_lock = Lock()


@activity.defn(name="search_waste_rules")
def search_waste_rules_stand_in(query: str) -> dict:
    return {
        "chunks": [
            {
                "source": "stand-in",
                "section": "Rules",
                "score": 1.0,
                "excerpt": "Stand-in rule.",
                "full_content": "Stand-in rule.",
            }
        ]
    }


@activity.defn(name="generate_plan_text")
def generate_plan_text_stand_in(request: dict) -> dict:
    with _attempts_lock:
        _attempts["generate_plan_text"] += 1
        attempt = _attempts["generate_plan_text"]
    if attempt == 1:
        raise RuntimeError("Stand-in failure on first attempt")
    return {"raw": '{"title": "Stand-in plan"}', "language": request["language"]}


@activity.defn(name="parse_plan")
def parse_plan_stand_in(raw: str) -> dict:
    return {"plan": {"title": "Stand-in plan"}}


@activity.defn(name="save_household_plan")
def save_household_plan_stand_in(request: dict) -> dict:
    return {"plan_id": "stand-in-plan-id"}


async def main() -> None:
    completed = False
    async with await WorkflowEnvironment.start_local(
        dev_server_download_version="v1.10.1",
        dev_server_startup_timeout=timedelta(minutes=1),
    ) as env:
        with ThreadPoolExecutor() as executor:
            worker = Worker(
                env.client,
                task_queue=TASK_QUEUE,
                workflows=[HouseholdPlanWorkflow],
                activities=[
                    search_waste_rules_stand_in,
                    generate_plan_text_stand_in,
                    parse_plan_stand_in,
                    save_household_plan_stand_in,
                ],
                activity_executor=executor,
            )
            async with worker:
                result = await env.client.execute_workflow(
                    HouseholdPlanWorkflow.run,
                    {
                        "household_size": 4,
                        "living_space": "apartment",
                        "challenges": ["mixed waste"],
                        "has_compost_interest": True,
                        "language": "en",
                        "client_id": "temporal-check",
                    },
                    id="household-plan-check",
                    task_queue=TASK_QUEUE,
                )
    attempts = _attempts["generate_plan_text"]
    completed = result.get("id") == "stand-in-plan-id"
    print(f"generate_plan_text attempts: {attempts}")
    print(f"Workflow completed: {completed}")
    assert completed, f"unexpected result: {result}"
    assert attempts == 2, f"expected 2 attempts, got {attempts}"
    print("PASS: workflow completed after one retried failure (2 attempts)")


if __name__ == "__main__":
    asyncio.run(main())
