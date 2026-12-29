"""Train or fine-tune a YOLO waste detector/segmenter with recorded metadata.

Requires `ultralytics` (and a GPU for practical training). The dataset must be
prepared first with `ml.dataset.split_dataset` or an existing YOLO data.yaml.

Usage:
    python -m ml.train --data path/to/dataset --config ml/config.json --dry-run
    python -m ml.train --data path/to/dataset --config ml/config.json
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import random
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ml.dataset import validate_yolo_dataset  # noqa: E402


def _load_config(path: Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _git_commit() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(BACKEND_DIR.parent),
            capture_output=True,
            text=True,
            timeout=5,
        )
        return out.stdout.strip() or None
    except Exception:
        return None


def _seed_everything(seed: int) -> None:
    random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:
        import numpy as np

        np.random.seed(seed)
    except Exception:
        pass
    try:
        import torch

        torch.manual_seed(seed)
    except Exception:
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Train YOLO on a waste dataset")
    parser.add_argument("--data", required=True, help="Dataset directory containing data.yaml")
    parser.add_argument("--config", default=str(Path(__file__).with_name("config.json")))
    parser.add_argument("--model", default=None, help="Override model checkpoint")
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true", help="Validate data and config only")
    parser.add_argument("--allow-issues", action="store_true", help="Train even if validation finds issues")
    parser.add_argument("--output-dir", default="runs/ecolens")
    args = parser.parse_args()

    config = _load_config(Path(args.config))
    if args.model:
        config["model"] = args.model
    if args.epochs:
        config["epochs"] = args.epochs
    data_dir = Path(args.data)
    data_yaml = data_dir / "data.yaml"
    if not data_yaml.exists():
        print(json.dumps({"status": "error", "reason": f"Missing {data_yaml}"}))
        return 1

    validation = validate_yolo_dataset(data_dir, num_classes=len(config.get("classes", [])) or None)
    metadata: dict[str, Any] = {
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "git_commit": _git_commit(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "config": config,
        "dataset_validation": validation,
    }
    print(json.dumps({"dataset_validation": {k: v for k, v in validation.items() if k != "issues"}}, indent=2))

    if not validation["valid"] and not args.allow_issues and not args.dry_run:
        print(json.dumps({"status": "blocked", "reason": "Dataset validation failed", "issues": validation["issues"][:10]}))
        return 1
    if args.dry_run:
        print(json.dumps({"status": "dry_run_ok", "metadata": metadata}, indent=2))
        return 0

    try:
        from ultralytics import YOLO  # type: ignore[import-not-found]
        import ultralytics  # type: ignore[import-not-found]
    except Exception as exc:
        print(
            json.dumps(
                {
                    "status": "unavailable",
                    "reason": "ultralytics is not installed. Install it with: pip install ultralytics",
                    "error": str(exc),
                }
            )
        )
        return 2

    _seed_everything(int(config.get("seed", 42)))
    metadata["ultralytics_version"] = getattr(ultralytics, "__version__", "unknown")

    model = YOLO(config["model"])
    train_kwargs: dict[str, Any] = {
        "data": str(data_yaml),
        "epochs": int(config.get("epochs", 100)),
        "imgsz": int(config.get("imgsz", 640)),
        "batch": int(config.get("batch", 16)),
        "lr0": float(config.get("lr0", 0.01)),
        "lrf": float(config.get("lrf", 0.01)),
        "momentum": float(config.get("momentum", 0.937)),
        "weight_decay": float(config.get("weight_decay", 0.0005)),
        "warmup_epochs": float(config.get("warmup_epochs", 3)),
        "seed": int(config.get("seed", 42)),
        "patience": int(config.get("patience", 20)),
        "workers": int(config.get("workers", 4)),
        "project": str(Path(args.output_dir)),
        "name": f"run-{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}",
        "exist_ok": False,
    }
    for key, value in (config.get("augment") or {}).items():
        train_kwargs[key] = value

    results = model.train(**train_kwargs)
    save_dir = Path(getattr(getattr(results, "save_dir", None), "__str__", lambda: "")() or "")
    metadata["status"] = "trained"
    metadata["save_dir"] = str(save_dir) if save_dir else None
    metadata["metrics"] = {
        k: float(v)
        for k, v in (getattr(results, "results_dict", None) or {}).items()
        if isinstance(v, (int, float))
    }
    if save_dir and save_dir.exists():
        (save_dir / "experiment.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(json.dumps({"status": "trained", "save_dir": metadata["save_dir"], "metrics": metadata["metrics"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
