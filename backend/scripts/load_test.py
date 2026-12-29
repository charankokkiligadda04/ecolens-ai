"""Controlled load test for a locally running EcoLens backend.

Runs non-AI endpoints (health, guides, visit) and an authenticated cached text
classification path is NOT included unless --include-classify is passed and a
mocked/configured backend is used, because live LLM calls cost quota.

Usage:
    python scripts/load_test.py --base-url http://127.0.0.1:8011 \
        --concurrency 10 --requests 200 --output ../reports/load_test_report.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from pathlib import Path

try:
    import httpx
except Exception as exc:  # pragma: no cover
    raise SystemExit(f"httpx is required for load testing: {exc}")


async def _worker(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    payload: dict | None,
    queue: asyncio.Queue,
    results: list[dict],
) -> None:
    while True:
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            return
        t0 = time.perf_counter()
        status = 0
        error = None
        try:
            if method == "GET":
                resp = await client.get(path)
            else:
                resp = await client.post(path, json=payload)
            status = resp.status_code
        except Exception as exc:
            error = type(exc).__name__
        results.append({"latency_ms": (time.perf_counter() - t0) * 1000.0, "status": status, "error": error})
        queue.task_done()


async def run_endpoint(
    base_url: str, method: str, path: str, payload: dict | None, concurrency: int, total: int
) -> dict:
    queue: asyncio.Queue = asyncio.Queue()
    for _ in range(total):
        queue.put_nowait(1)
    results: list[dict] = []
    limits = httpx.Limits(max_connections=concurrency * 2, max_keepalive_connections=concurrency)
    timeout = httpx.Timeout(10.0)
    started = time.perf_counter()
    async with httpx.AsyncClient(base_url=base_url, limits=limits, timeout=timeout) as client:
        workers = [
            asyncio.create_task(_worker(client, method, path, payload, queue, results))
            for _ in range(concurrency)
        ]
        await asyncio.gather(*workers)
    elapsed = time.perf_counter() - started
    latencies = sorted(r["latency_ms"] for r in results)
    ok = sum(1 for r in results if 200 <= r["status"] < 300)
    errors = sum(1 for r in results if r["error"])
    p95_idx = max(0, min(len(latencies) - 1, int(round(0.95 * len(latencies))) - 1))
    return {
        "endpoint": f"{method} {path}",
        "concurrency": concurrency,
        "requests": total,
        "ok": ok,
        "error_count": errors,
        "success_rate": round(ok / total, 4) if total else 0.0,
        "rps": round(total / elapsed, 2) if elapsed > 0 else 0.0,
        "duration_s": round(elapsed, 3),
        "latency_ms": {
            "mean": round(statistics.fmean(latencies), 2) if latencies else 0.0,
            "median": round(statistics.median(latencies), 2) if latencies else 0.0,
            "p95": round(latencies[p95_idx], 2) if latencies else 0.0,
            "max": round(latencies[-1], 2) if latencies else 0.0,
        },
    }


async def main_async(args: argparse.Namespace) -> dict:
    scenarios = [
        ("GET", "/health", None),
        ("GET", "/api/guides", None),
        ("GET", "/api/guides/plastic", None),
        ("POST", "/api/visit", None),
    ]
    report: dict = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "base_url": args.base_url,
        "notes": "Local run against an in-memory database with AI keys disabled. Results apply to this machine only.",
        "scenarios": [],
    }
    for method, path, payload in scenarios:
        result = await run_endpoint(args.base_url, method, path, payload, args.concurrency, args.requests)
        report["scenarios"].append(result)
        print(json.dumps(result))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a controlled load test")
    parser.add_argument("--base-url", default="http://127.0.0.1:8011")
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--output", default="reports/load_test_report.json")
    args = parser.parse_args()
    report = asyncio.run(main_async(args))
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    md_path = out_path.with_suffix(".md")
    lines = [
        "# Controlled Local Load Test Report",
        "",
        f"Generated: {report['generated_at']}",
        f"Target: `{report['base_url']}` (local uvicorn, in-memory DB, AI keys disabled)",
        f"Concurrency: {args.concurrency}, requests per endpoint: {args.requests}",
        "",
        "| Endpoint | OK / Total | RPS | Mean ms | Median ms | P95 ms | Max ms |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for s in report["scenarios"]:
        lat = s["latency_ms"]
        lines.append(
            f"| {s['endpoint']} | {s['ok']} / {s['requests']} | {s['rps']} | {lat['mean']} | {lat['median']} | {lat['p95']} | {lat['max']} |"
        )
    lines += [
        "",
        "These numbers measure one local machine and one endpoint set. They do not describe the deployed Render free tier or LLM latency.",
    ]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"json": str(out_path), "markdown": str(md_path)}))


if __name__ == "__main__":
    main()
