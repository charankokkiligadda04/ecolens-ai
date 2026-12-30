"""Evaluate a YOLO checkpoint on a labelled split and write a research report.

Usage:
    python -m ml.evaluate --model runs/ecolens/run-xxx/weights/best.pt \
        --images data/test/images --labels data/test/labels --output reports/yolo_eval.json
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

from ml.metrics import evaluate_detections, latency_stats, model_size_bytes  # noqa: E402

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def load_ground_truth(labels_dir: Path, image_stems: set[str]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Read YOLO detection/segmentation labels and convert them to xyxy boxes."""
    gts: list[dict[str, Any]] = []
    cls_map: dict[str, str] = {}
    for txt in sorted(labels_dir.glob("*.txt")):
        stem = txt.stem
        if image_stems and stem not in image_stems:
            continue
        for line in txt.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split()
            if len(parts) < 5:
                continue
            try:
                cls_id = int(float(parts[0]))
                vals = [float(v) for v in parts[1:]]
            except ValueError:
                continue
            if len(vals) == 4:
                cx, cy, w, h = vals
                x1, y1, x2, y2 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
            else:
                xs = vals[0::2]
                ys = vals[1::2]
                x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
            gts.append(
                {
                    "image_id": stem,
                    "class_id": cls_id,
                    "bbox": [x1 * 1000, y1 * 1000, x2 * 1000, y2 * 1000],
                }
            )
    return gts, cls_map


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate a YOLO model")
    parser.add_argument("--model", required=True)
    parser.add_argument("--images", required=True)
    parser.add_argument("--labels", required=True)
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--output", default="reports/yolo_eval.json")
    parser.add_argument("--experiment", default=None, help="Optional experiment.json for metadata")
    parser.add_argument("--markdown", default=None, help="Optional markdown report path")
    args = parser.parse_args()

    images_dir = Path(args.images)
    labels_dir = Path(args.labels)
    image_paths = sorted(p for p in images_dir.glob("*") if p.suffix.lower() in IMAGE_EXTS)
    if not image_paths:
        print(json.dumps({"status": "error", "reason": f"No images in {images_dir}"}))
        return 1

    try:
        from ultralytics import YOLO  # type: ignore[import-not-found]
    except Exception as exc:
        print(json.dumps({"status": "unavailable", "reason": "ultralytics is not installed", "error": str(exc)}))
        return 2

    model = YOLO(args.model)
    class_names = [str(v) for _, v in sorted((model.names or {}).items())]
    stems = {p.stem for p in image_paths}
    gts, _ = load_ground_truth(labels_dir, stems)

    # Warm up model loading and lazy inference once before timing.
    model.predict(source=str(image_paths[0]), conf=args.conf, imgsz=args.imgsz, verbose=False)

    predictions: list[dict[str, Any]] = []
    latencies: list[float] = []
    for img_path in image_paths:
        t0 = time.perf_counter()
        results = model.predict(source=str(img_path), conf=args.conf, imgsz=args.imgsz, verbose=False)
        latencies.append((time.perf_counter() - t0) * 1000.0)
        if not results:
            continue
        res = results[0]
        boxes = getattr(res, "boxes", None)
        if boxes is None:
            continue
        names = getattr(res, "names", {}) or {}
        for box in boxes:
            try:
                cls_id = int(box.cls[0].item())
                conf = float(box.conf[0].item())
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
            except Exception:
                continue
            predictions.append(
                {
                    "image_id": img_path.stem,
                    "class_id": cls_id,
                    "class_name": str(names.get(cls_id, cls_id)),
                    "bbox": [x1, y1, x2, y2],
                    "confidence": conf,
                }
            )

    # Ground-truth boxes use normalized coordinates scaled by 1000. Predictions are
    # already in pixels, so convert ground-truth boxes to pixels per image.
    try:
        from PIL import Image

        px_gt: list[dict[str, Any]] = []
        sizes: dict[str, tuple[int, int]] = {}
        for p in image_paths:
            with Image.open(p) as img:
                sizes[p.stem] = img.size
        for gt in gts:
            w, h = sizes.get(gt["image_id"], (1000, 1000))
            x1, y1, x2, y2 = gt["bbox"]
            px_gt.append(
                {
                    **gt,
                    "bbox": [x1 / 1000 * w, y1 / 1000 * h, x2 / 1000 * w, y2 / 1000 * h],
                }
            )
        gts = px_gt
    except Exception:
        pass

    metrics = evaluate_detections(predictions, gts, class_names=class_names, conf_threshold=args.conf)
    report = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "model": str(args.model),
        "model_size_bytes": model_size_bytes(args.model),
        "images": len(image_paths),
        "latency": latency_stats(latencies),
        "metrics": metrics,
    }
    if args.experiment and Path(args.experiment).exists():
        report["experiment"] = json.loads(Path(args.experiment).read_text(encoding="utf-8"))
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.markdown:
        md_path = Path(args.markdown)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            "# Computer Vision Baseline Evaluation",
            "",
            f"Generated: {report['generated_at']}",
            "",
            f"- Model: `{args.model}` ({report['model_size_bytes']} bytes)",
            f"- Test images: {report['images']}",
            f"- Confidence threshold: {args.conf}; input size: {args.imgsz}",
            f"- Latency (ms, warm): mean {report['latency']['mean_ms']}, median {report['latency']['median_ms']}, p95 {report['latency']['p95_ms']}, max {report['latency']['max_ms']}",
            "",
            "## Overall detection metrics",
            "",
            "| Metric | Value |",
            "| :--- | ---: |",
            f"| Predictions | {metrics['predictions']} |",
            f"| Ground-truth boxes | {metrics['ground_truths']} |",
            f"| TP / FP / FN (IoU 0.5) | {metrics['tp']} / {metrics['fp']} / {metrics['fn']} |",
            f"| Precision | {metrics['precision']:.4f} |",
            f"| Recall | {metrics['recall']:.4f} |",
            f"| F1 | {metrics['f1']:.4f} |",
            f"| mAP50 | {metrics['mAP50']:.4f} |",
            f"| mAP50-95 | {metrics['mAP50_95']:.4f} |",
            "",
            "## Class-wise results",
            "",
            "| Class | GT boxes | Precision | Recall | F1 | AP50 |",
            "| :--- | ---: | ---: | ---: | ---: | ---: |",
        ]
        for cls_name, vals in metrics["per_class"].items():
            lines.append(
                f"| {cls_name} | {vals['gt_count']} | {vals['precision']:.4f} | {vals['recall']:.4f} | {vals['f1']:.4f} | {vals['ap50']:.4f} |"
            )
        md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(out_path), "mAP50": metrics["mAP50"], "mAP50_95": metrics["mAP50_95"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
