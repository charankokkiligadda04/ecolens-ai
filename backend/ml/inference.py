"""Inference helpers for local YOLO checkpoints.

The running backend uses `app.services.vision_engine.YOLOProvider`. This module
provides the same adapter for scripts and documents the expected output schema.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.vision_engine import YOLOProvider  # noqa: E402


def predict(image_path: Path, model_path: str | None = None, confidence: float = 0.25) -> dict:
    provider = YOLOProvider(model_path=model_path or "", confidence=confidence)
    items, status = provider.detect(Path(image_path).read_bytes())
    return {"status": status, "count": len(items), "detections": items}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local YOLO inference on one image")
    parser.add_argument("--model", default="", help="Path to YOLO weights")
    parser.add_argument("--image", required=True)
    parser.add_argument("--conf", type=float, default=0.25)
    args = parser.parse_args()
    result = predict(Path(args.image), args.model, args.conf)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] != "not_configured" else 2


if __name__ == "__main__":
    raise SystemExit(main())
