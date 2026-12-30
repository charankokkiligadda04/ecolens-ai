"""Temporal worker for HouseholdPlanWorkflow.

Needs the backend app dependencies installed in backend/.venv. Do not run this
until the backend environment is configured if you want real activities.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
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

import activities
from temporalio.client import Client
from temporalio.envconfig import ClientConfig
from temporalio.worker import Worker
from workflows import HouseholdPlanWorkflow

TASK_QUEUE = "ecolens-household-plan"


async def main() -> None:
    config = ClientConfig.load_client_connect_config()
    config.setdefault("target_host", "localhost:7233")
    client = await Client.connect(**config)
    worker = Worker(
        client,
        task_queue=TASK_QUEUE,
        workflows=[HouseholdPlanWorkflow],
        activities=[
            activities.search_waste_rules,
            activities.generate_plan_text,
            activities.parse_plan,
            activities.save_household_plan,
        ],
        activity_executor=ThreadPoolExecutor(),
    )
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
