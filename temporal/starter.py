"""Starter that runs the real HouseholdPlanWorkflow.

WARNING: this calls the real activities. It runs the RAG search, makes a real
LLM request, and writes a plan record to the configured database.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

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

from temporalio.client import Client
from temporalio.envconfig import ClientConfig
from workflows import HouseholdPlanWorkflow

TASK_QUEUE = "ecolens-household-plan"


async def main() -> None:
    config = ClientConfig.load_client_connect_config()
    config.setdefault("target_host", "localhost:7233")
    client = await Client.connect(**config)
    workflow_id = f"household-plan-{uuid4()}"
    request = {
        "household_size": 4,
        "living_space": "apartment",
        "challenges": ["mixed waste", "limited space for bins"],
        "has_compost_interest": True,
        "language": "en",
        "client_id": "temporal-starter",
    }
    result = await client.execute_workflow(
        HouseholdPlanWorkflow.run,
        request,
        id=workflow_id,
        task_queue=TASK_QUEUE,
    )
    print(f"Workflow ID: {workflow_id}")
    print(f"Plan ID: {result.get('id')}")
    print(f"Language: {result.get('language')}")
    print(f"Title: {(result.get('plan') or {}).get('title')}")


if __name__ == "__main__":
    asyncio.run(main())
