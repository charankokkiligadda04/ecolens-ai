"""Benchmark two detection systems on the identical test set.

Each system is supplied as a predictions JSON file with the same schema used by
`ml.metrics.evaluate_detections`:
    [{"image_id", "class_id", "bbox": [x1,y1,x2,y2], "confidence"}]

Ground truth uses:
    [{"image_id", "class_id", "bbox": [x1,y1,x2,y2]}]

Usage:
    python -m ml.benchmark --gt test_gt.json \
        --baseline roboflow_preds.json --candidate yolo_preds.json \
        --output reports/model_benchmark.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.metrics import evaluate_detections  # noqa: E402


def _load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def benchmark(
    gt: list[dict[str, Any]],
    systems: dict[str, list[dict[str, Any]]],
    class_names: list[str] | None = None,
    conf_threshold: float = 0.25,
) -> dict[str, Any]:
    results: dict[str, Any] = {}
    for name, preds in systems.items():
        results[name] = evaluate_detections(
            preds, gt, class_names=class_names, conf_threshold=conf_threshold
        )
    comparison = []
    for metric in ("precision", "recall", "f1", "mAP50", "mAP50_95"):
        row = {"metric": metric}
        row.update({name: results[name][metric] for name in systems})
        comparison.append(row)
    return {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "systems": results, "comparison": comparison}


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare two detection systems on one test set")
    parser.add_argument("--gt", required=True, help="Ground-truth JSON file")
    parser.add_argument("--baseline", required=True, help="Baseline predictions JSON file")
    parser.add_argument("--candidate", required=True, help="Candidate predictions JSON file")
    parser.add_argument("--baseline-name", default="baseline")
    parser.add_argument("--candidate-name", default="candidate")
    parser.add_argument("--classes", default="", help="Comma-separated class names")
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--output", default="reports/model_benchmark.json")
    args = parser.parse_args()

    gt = _load_json(Path(args.gt))
    systems = {
        args.baseline_name: _load_json(Path(args.baseline)),
        args.candidate_name: _load_json(Path(args.candidate)),
    }
    class_names = [c.strip() for c in args.classes.split(",") if c.strip()] or None
    report = benchmark(gt, systems, class_names=class_names, conf_threshold=args.conf)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(out_path), "comparison": report["comparison"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
