"""Computer-vision engine: YOLO detection adapter, hybrid fusion, calibration,
uncertainty estimation, unknown-waste flagging, and polygon alignment.

Design goals:
- Works with zero extra dependencies by returning an empty result when
  `ultralytics` or a model file is missing.
- Supports locally trained YOLO detection/segmentation checkpoints through
  YOLO_MODEL_PATH, alongside the existing Roboflow and VLM pipeline.
- Produces outputs in the same shape as Roboflow detections so the existing
  fusion and UI code can consume them without changes.
"""

from __future__ import annotations

import io
import logging
import math
import threading
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)

# Confidence used to call a prediction "unknown / needs review".
UNKNOWN_CONFIDENCE_THRESHOLD = 0.45
LOW_CONFIDENCE_THRESHOLD = 0.60
HIGH_CONFIDENCE_THRESHOLD = 0.80

# Terms that mark a detected item as hazardous or e-waste for safety warnings.
HAZARD_KEYWORDS = (
    "battery", "batteries", "syringe", "needle", "medicine", "pesticide", "paint",
    "thinner", "bleach", "acid", "mercury", "thermometer", "aerosol", "chemical",
    "bulb", "cfl", "led", "pcb", "circuit", "charger", "cable", "phone", "laptop",
    "e-waste", "ewaste", "electronic",
)


class YOLOProvider:
    """Lazy, thread-safe local YOLO inference adapter (detection or segmentation)."""

    def __init__(self, model_path: str | None = None, confidence: float | None = None) -> None:
        self._model_path = (model_path if model_path is not None else settings.yolo_model_path).strip()
        self._confidence = float(
            confidence if confidence is not None else settings.yolo_confidence
        )
        self._model: Any = None
        self._load_attempted = False
        self._lock = threading.Lock()
        self.last_status = "not_loaded"

    @property
    def configured(self) -> bool:
        return bool(self._model_path)

    def _load(self) -> Any:
        with self._lock:
            if self._load_attempted:
                return self._model
            self._load_attempted = True
            if not self._model_path:
                self.last_status = "not_configured"
                return None
            try:
                from ultralytics import YOLO  # type: ignore[import-not-found]

                self._model = YOLO(self._model_path)
                self.last_status = f"loaded:{self._model_path}"
                logger.info("Local YOLO model loaded from %s", self._model_path)
            except Exception as exc:
                self.last_status = f"load_failed:{type(exc).__name__}"
                logger.warning("YOLO model unavailable (%s): %s", self._model_path, exc)
                self._model = None
            return self._model

    def detect(self, image_bytes: bytes) -> tuple[list[dict[str, Any]], str]:
        """Run local YOLO inference and return Roboflow-shaped detections."""
        if not self._model_path:
            self.last_status = "not_configured"
            return [], self.last_status
        model = self._load()
        if model is None:
            return [], self.last_status
        try:
            from PIL import Image

            img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            width, height = img.size
            results = model.predict(
                img, conf=self._confidence, verbose=False
            )
            out: list[dict[str, Any]] = []
            if not results:
                self.last_status = "ok:empty"
                return [], self.last_status
            res = results[0]
            names = getattr(res, "names", {}) or {}
            boxes = getattr(res, "boxes", None)
            masks = getattr(res, "masks", None)
            mask_xy = getattr(masks, "xy", None) if masks is not None else None
            if boxes is None:
                self.last_status = "ok:empty"
                return [], self.last_status
            for idx, box in enumerate(boxes):
                try:
                    cls_id = int(box.cls[0].item()) if hasattr(box, "cls") else 0
                    conf = float(box.conf[0].item()) if hasattr(box, "conf") else 0.5
                    coords = [float(v) for v in box.xyxy[0].tolist()]
                except Exception:
                    continue
                x1 = max(0.0, min(100.0, coords[0] / max(1, width) * 100))
                y1 = max(0.0, min(100.0, coords[1] / max(1, height) * 100))
                x2 = max(0.0, min(100.0, coords[2] / max(1, width) * 100))
                y2 = max(0.0, min(100.0, coords[3] / max(1, height) * 100))
                polygon: list[list[float]] | None = None
                if mask_xy is not None and idx < len(mask_xy):
                    try:
                        pts = [
                            [
                                round(max(0.0, min(100.0, float(px) / max(1, width) * 100)), 1),
                                round(max(0.0, min(100.0, float(py) / max(1, height) * 100)), 1),
                            ]
                            for px, py in mask_xy[idx].tolist()
                        ]
                        if len(pts) >= 3:
                            polygon = pts
                    except Exception:
                        polygon = None
                label = names.get(cls_id, f"class_{cls_id}") if isinstance(names, dict) else str(cls_id)
                out.append(
                    {
                        "item_name": str(label).replace("_", " "),
                        "material": "detected",
                        "condition": "visible in photo",
                        "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                        "point": [round((x1 + x2) / 2, 1), round((y1 + y2) / 2, 1)],
                        "polygon": polygon,
                        "confidence": round(max(0.0, min(1.0, conf)), 3),
                        "source": "yolo",
                    }
                )
            self.last_status = f"ok:items={len(out)}"
            return out, self.last_status
        except Exception as exc:
            self.last_status = f"inference_failed:{type(exc).__name__}"
            logger.warning("YOLO inference failed: %s", exc)
            return [], self.last_status


yolo_provider = YOLOProvider()


def calibrate_confidence(raw_confidence: float, temperature: float | None = None) -> float:
    """Temperature-scale a confidence value on the log-odds scale.

    temperature = 1.0 returns the input unchanged. Values > 1 soften
    overconfident predictions; values < 1 sharpen underconfident ones.
    The default is 1.0 because no calibration set has been fitted yet;
    fit CONFIDENCE_TEMPERATURE on a labelled validation split to use it.
    """
    try:
        p = max(1e-6, min(1 - 1e-6, float(raw_confidence)))
    except (TypeError, ValueError):
        p = 0.5
    t = float(temperature if temperature is not None else settings.confidence_temperature)
    if not t or abs(t - 1.0) < 1e-9:
        return round(p, 4)
    t = max(0.05, min(20.0, t))
    logit = math.log(p / (1.0 - p))
    scaled = 1.0 / (1.0 + math.exp(-logit / t))
    return round(max(0.0, min(1.0, scaled)), 4)


def uncertainty_fields(confidence: float) -> dict[str, Any]:
    """Return uncertainty, confidence level, and review flag for a confidence."""
    conf = max(0.0, min(1.0, float(confidence)))
    if conf >= HIGH_CONFIDENCE_THRESHOLD:
        level = "high"
    elif conf >= LOW_CONFIDENCE_THRESHOLD:
        level = "medium"
    else:
        level = "low"
    return {
        "uncertainty": round(1.0 - conf, 3),
        "confidence_level": level,
        "is_uncertain": conf < LOW_CONFIDENCE_THRESHOLD,
        "is_unknown": conf < UNKNOWN_CONFIDENCE_THRESHOLD,
    }


def bbox_iou(a: list[float] | None, b: list[float] | None) -> float:
    if not a or not b or len(a) != 4 or len(b) != 4:
        return 0.0
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0:
        return 0.0
    area_a = max(1e-6, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(1e-6, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / (area_a + area_b - inter)


def snap_polygon_to_bbox(
    polygon: list[list[float]] | None, bbox: list[float] | None
) -> list[list[float]] | None:
    """Clip polygon points to the bounding box and drop degenerate polygons.

    Removes duplicate consecutive vertices and rejects polygons with fewer than
    3 points after clipping. This improves mask/box alignment.
    """
    if not polygon or len(polygon) < 3:
        return None
    pts: list[list[float]] = []
    for pt in polygon:
        if not isinstance(pt, (list, tuple)) or len(pt) != 2:
            continue
        x, y = float(pt[0]), float(pt[1])
        if bbox and len(bbox) == 4:
            x = max(bbox[0], min(bbox[2], x))
            y = max(bbox[1], min(bbox[3], y))
        x = round(max(0.0, min(100.0, x)), 1)
        y = round(max(0.0, min(100.0, y)), 1)
        if not pts or pts[-1] != [x, y]:
            pts.append([x, y])
    if len(pts) >= 2 and pts[0] == pts[-1]:
        pts.pop()
    if len(pts) < 3:
        return None
    area = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        area += x1 * y2 - x2 * y1
    if abs(area / 2.0) < 1.0:  # less than 1% of image area
        return None
    return pts


def fuse_segmentations(
    primary: list[dict[str, Any]],
    secondary: list[dict[str, Any]],
    iou_threshold: float = 0.45,
) -> list[dict[str, Any]]:
    """Merge detections from two providers; keep the higher-confidence mask on overlap."""
    merged: list[dict[str, Any]] = []
    seen: list[dict[str, Any]] = []
    candidates = [
        item
        for source_items in (primary or [], secondary or [])
        for item in source_items
        if isinstance(item, dict)
    ]
    candidates.sort(key=lambda d: float(d.get("confidence", 0.0) or 0.0), reverse=True)
    for item in candidates:
        if any(bbox_iou(item.get("bbox"), s.get("bbox")) > iou_threshold for s in seen):
            continue
        candidate = dict(item)
        if candidate.get("polygon"):
            aligned = snap_polygon_to_bbox(candidate.get("polygon"), candidate.get("bbox"))
            candidate["polygon"] = aligned
        seen.append(candidate)
        merged.append(candidate)
    merged.sort(key=lambda d: float(d.get("confidence", 0.0) or 0.0), reverse=True)
    return merged[:12]


def is_hazardous_item(item_name: str, material: str = "") -> bool:
    """Heuristic flag for hazardous / e-waste keywords in a detected label."""
    text = f"{item_name} {material}".lower()
    return any(term in text for term in HAZARD_KEYWORDS)


def detection_summary(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize provider outputs for health/diagnostics."""
    confidences = [float(i.get("confidence", 0.0) or 0.0) for i in items]
    return {
        "count": len(items),
        "mean_confidence": round(sum(confidences) / len(confidences), 3) if confidences else None,
        "polygon_count": sum(1 for i in items if i.get("polygon")),
        "sources": sorted({str(i.get("source", "roboflow")) for i in items}),
    }
