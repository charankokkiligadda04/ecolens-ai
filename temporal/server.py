"""Local Temporal dev server with Web UI.

Development only: workflow history is kept in memory and lost on exit.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from datetime import timedelta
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

from temporalio.testing import WorkflowEnvironment


async def main() -> None:
    env = await WorkflowEnvironment.start_local(
        dev_server_download_version="v1.10.1",
        dev_server_startup_timeout=timedelta(minutes=1),
        port=7233,
        ui=True,
        ui_port=8233,
    )
    try:
        print("Temporal Web UI: http://localhost:8233", flush=True)
        await asyncio.Event().wait()
    finally:
        await env.shutdown()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
