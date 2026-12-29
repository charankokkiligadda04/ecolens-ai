"""Object-detection metrics implemented in pure Python.

Supports precision, recall, F1, per-class AP, mAP@0.5, mAP@0.5:0.95, confusion
matrix, latency statistics, and model size. No heavy dependencies are needed, so
the evaluation code runs on any machine and is easy to verify in unit tests.
"""

from __future__ import annotations

import statistics
from collections import Counter
from typing import Any, Iterable

Box = Iterable[float]


def _as_box(box: Box) -> list[float]:
    vals = [float(v) for v in box]
    if len(vals) != 4:
        raise ValueError("bbox must have 4 values [x1, y1, x2, y2]")
    x1, x2 = min(vals[0], vals[2]), max(vals[0], vals[2])
    y1, y2 = min(vals[1], vals[3]), max(vals[1], vals[3])
    return [x1, y1, x2, y2]


def box_iou(box_a: Box, box_b: Box) -> float:
    """Intersection-over-union of two [x1, y1, x2, y2] boxes."""
    ax1, ay1, ax2, ay2 = _as_box(box_a)
    bx1, by1, bx2, by2 = _as_box(box_b)
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    denom = area_a + area_b - inter
    return inter / denom if denom > 0 else 0.0


def precision_recall_f1(tp: int, fp: int, fn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def _group_by_image(records: list[dict[str, Any]]) -> dict[Any, list[dict[str, Any]]]:
    grouped: dict[Any, list[dict[str, Any]]] = {}
    for rec in records:
        grouped.setdefault(rec["image_id"], []).append(rec)
    return grouped


def match_image(
    predictions: list[dict[str, Any]],
    ground_truths: list[dict[str, Any]],
    iou_threshold: float = 0.5,
) -> tuple[list[bool], set[int], set[int]]:
    """Greedy matching for one image.

    Returns (is_tp per prediction sorted by confidence desc, matched_gt_ids, unmatched_pred_ids).
    A prediction is a true positive when it has the same class and IoU >= threshold
    with an unmatched ground-truth box.
    """
    preds = sorted(predictions, key=lambda p: float(p.get("confidence", 0.0)), reverse=True)
    matched_gt: set[int] = set()
    is_tp: list[bool] = []
    unmatched_pred: set[int] = set()
    for pred in preds:
        best_iou = 0.0
        best_idx: int | None = None
        for idx, gt in enumerate(ground_truths):
            if idx in matched_gt:
                continue
            if int(gt.get("class_id", -1)) != int(pred.get("class_id", -2)):
                continue
            iou = box_iou(pred["bbox"], gt["bbox"])
            if iou >= iou_threshold and iou > best_iou:
                best_iou = iou
                best_idx = idx
        if best_idx is not None:
            matched_gt.add(best_idx)
            is_tp.append(True)
        else:
            is_tp.append(False)
            # Track unmatched prediction index in the original order.
            unmatched_pred.add(id(pred))
    return is_tp, matched_gt, unmatched_pred


def average_precision(confidences: list[float], is_tp: list[bool], total_gt: int) -> float:
    """All-point interpolated AP (COCO/VOC style)."""
    if total_gt <= 0:
        return 0.0
    if not confidences:
        return 0.0
    order = sorted(range(len(confidences)), key=lambda i: confidences[i], reverse=True)
    tp_cum = 0
    fp_cum = 0
    recalls: list[float] = []
    precisions: list[float] = []
    for idx in order:
        if is_tp[idx]:
            tp_cum += 1
        else:
            fp_cum += 1
        recalls.append(tp_cum / total_gt)
        precisions.append(tp_cum / (tp_cum + fp_cum))
    # Make precision monotonic (precision envelope).
    for i in range(len(precisions) - 2, -1, -1):
        precisions[i] = max(precisions[i], precisions[i + 1])
    ap = 0.0
    prev_recall = 0.0
    for recall, precision in zip(recalls, precisions):
        ap += (recall - prev_recall) * precision
        prev_recall = recall
    return round(ap, 4)


def evaluate_detections(
    predictions: list[dict[str, Any]],
    ground_truths: list[dict[str, Any]],
    class_names: list[str] | None = None,
    iou_thresholds: tuple[float, ...] | None = None,
    conf_threshold: float = 0.25,
) -> dict[str, Any]:
    """Evaluate detections on a set with identical schema to YOLO/COCO predictions.

    predictions: [{"image_id", "class_id", "bbox": [x1,y1,x2,y2], "confidence"}]
    ground_truths: [{"image_id", "class_id", "bbox": [x1,y1,x2,y2]}]
    """
    thresholds = iou_thresholds or tuple(round(0.5 + 0.05 * i, 2) for i in range(10))
    preds = [p for p in predictions if float(p.get("confidence", 0.0)) >= conf_threshold]
    preds_by_img = _group_by_image(preds)
    gts_by_img = _group_by_image(ground_truths)
    class_ids = sorted(
        {int(p["class_id"]) for p in preds} | {int(g["class_id"]) for g in ground_truths}
    )
    names = {i: (class_names[i] if class_names and i < len(class_names) else str(i)) for i in class_ids}

    ap_by_iou: dict[str, dict[str, float]] = {}
    for thr in thresholds:
        per_class_ap: dict[str, float] = {}
        for class_id in class_ids:
            tp_flags: list[bool] = []
            confs: list[float] = []
            total_gt = 0
            for image_id in sorted(set(preds_by_img) | set(gts_by_img), key=str):
                img_preds = [p for p in preds_by_img.get(image_id, []) if int(p["class_id"]) == class_id]
                img_gts = [g for g in gts_by_img.get(image_id, []) if int(g["class_id"]) == class_id]
                total_gt += len(img_gts)
                if not img_preds:
                    continue
                ordered = sorted(img_preds, key=lambda p: float(p.get("confidence", 0.0)), reverse=True)
                matched: set[int] = set()
                for pred in ordered:
                    best_iou, best_idx = 0.0, None
                    for idx, gt in enumerate(img_gts):
                        if idx in matched:
                            continue
                        iou = box_iou(pred["bbox"], gt["bbox"])
                        if iou >= thr and iou > best_iou:
                            best_iou, best_idx = iou, idx
                    tp_flags.append(best_idx is not None)
                    confs.append(float(pred.get("confidence", 0.0)))
                    if best_idx is not None:
                        matched.add(best_idx)
            per_class_ap[names[class_id]] = average_precision(confs, tp_flags, total_gt)
        ap_by_iou[f"{thr:.2f}"] = per_class_ap

    def _mean_map(threshold: float) -> float:
        per_class = ap_by_iou[f"{threshold:.2f}"]
        return round(statistics.fmean(per_class.values()), 4) if per_class else 0.0

    # Global TP/FP/FN and confusion matrix at IoU 0.5 on filtered predictions.
    tp = fp = fn = 0
    confusion: Counter[tuple[str, str]] = Counter()
    for image_id in sorted(set(preds_by_img) | set(gts_by_img), key=str):
        img_preds = sorted(
            preds_by_img.get(image_id, []),
            key=lambda p: float(p.get("confidence", 0.0)),
            reverse=True,
        )
        img_gts = gts_by_img.get(image_id, [])
        matched: set[int] = set()
        for pred in img_preds:
            best_iou, best_idx = 0.0, None
            for idx, gt in enumerate(img_gts):
                if idx in matched or int(gt["class_id"]) != int(pred["class_id"]):
                    continue
                iou = box_iou(pred["bbox"], gt["bbox"])
                if iou >= 0.5 and iou > best_iou:
                    best_iou, best_idx = iou, idx
            if best_idx is not None:
                matched.add(best_idx)
                tp += 1
                confusion[(names[int(pred["class_id"])], names[int(img_gts[best_idx]["class_id"])])] += 1
            else:
                fp += 1
                confusion[(names[int(pred["class_id"])], "background")] += 1
        for idx, gt in enumerate(img_gts):
            if idx not in matched:
                fn += 1
                confusion[("background", names[int(gt["class_id"])])] += 1

    prf = precision_recall_f1(tp, fp, fn)
    map50 = _mean_map(0.5)
    map5095 = round(statistics.fmean(_mean_map(t) for t in thresholds), 4)
    per_class_50 = ap_by_iou["0.50"]
    # Class-wise precision/recall at IoU 0.5.
    class_wise: dict[str, dict[str, float]] = {}
    for class_id in class_ids:
        c_tp = sum(
            count
            for (pred_cls, _gt_cls), count in confusion.items()
            if pred_cls == names[class_id] and _gt_cls != "background"
        )
        c_fp = sum(
            count
            for (pred_cls, gt_cls), count in confusion.items()
            if pred_cls == names[class_id] and gt_cls == "background"
        )
        c_fn = sum(
            count
            for (pred_cls, gt_cls), count in confusion.items()
            if gt_cls == names[class_id] and pred_cls == "background"
        )
        class_wise[names[class_id]] = {
            **precision_recall_f1(c_tp, c_fp, c_fn),
            "ap50": per_class_50.get(names[class_id], 0.0),
            "gt_count": sum(1 for g in ground_truths if int(g["class_id"]) == class_id),
        }

    return {
        "images_evaluated": len(set(preds_by_img) | set(gts_by_img)),
        "predictions": len(preds),
        "ground_truths": len(ground_truths),
        "conf_threshold": conf_threshold,
        "precision": prf["precision"],
        "recall": prf["recall"],
        "f1": prf["f1"],
        "mAP50": map50,
        "mAP50_95": map5095,
        "per_class": class_wise,
        "ap_by_iou": ap_by_iou,
        "confusion_matrix": {
            f"{pred_cls}->{gt_cls}": count for (pred_cls, gt_cls), count in sorted(confusion.items())
        },
        **{f"tp": tp, "fp": fp, "fn": fn},
    }


def latency_stats(latencies_ms: list[float]) -> dict[str, float]:
    """Return mean, median, p95 and max latency in milliseconds."""
    if not latencies_ms:
        return {"count": 0, "mean_ms": 0.0, "median_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0}
    ordered = sorted(latencies_ms)
    p95_index = max(0, min(len(ordered) - 1, int(round(0.95 * len(ordered))) - 1))
    return {
        "count": len(ordered),
        "mean_ms": round(statistics.fmean(ordered), 3),
        "median_ms": round(statistics.median(ordered), 3),
        "p95_ms": round(ordered[p95_index], 3),
        "max_ms": round(ordered[-1], 3),
    }


def model_size_bytes(path: str) -> int:
    """Return model file size in bytes (0 when the file is missing)."""
    import os

    try:
        return os.path.getsize(path)
    except OSError:
        return 0
