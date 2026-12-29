"""Image quality validation for low-light, blurry, tiny, and corrupt uploads.

Uses Pillow + NumPy, which are lightweight and already available in the project.
All thresholds are heuristics, not model-actuarate scores; they flag photos that
are likely to produce unreliable segmentation so the caller can warn or ask for
a retake.
"""

from __future__ import annotations

import io
from typing import Any

try:  # Pillow is optional at import time so the app still boots without it.
    from PIL import Image, UnidentifiedImageError
except Exception:  # pragma: no cover - exercised only when Pillow is missing
    Image = None  # type: ignore[assignment]
    UnidentifiedImageError = Exception  # type: ignore[assignment,misc]

MIN_WIDTH = 320
MIN_HEIGHT = 240
MIN_BRIGHTNESS = 45.0       # mean gray level (0..255)
MAX_BRIGHTNESS = 245.0
MIN_CONTRAST = 12.0         # std of gray levels
MAX_BLUR_VARIANCE = 35.0    # variance of Laplacian; low = blurry
LOW_QUALITY_SCORE = 45.0


def _laplacian_variance(gray) -> float:
    """Compute variance of the 4-neighbour Laplacian using NumPy only."""
    try:
        import numpy as np
    except Exception:  # pragma: no cover
        return -1.0
    arr = np.asarray(gray, dtype=np.float32)
    if arr.shape[0] < 3 or arr.shape[1] < 3:
        return 0.0
    lap = (
        arr[:-2, 1:-1] + arr[2:, 1:-1] + arr[1:-1, :-2] + arr[1:-1, 2:]
        - 4.0 * arr[1:-1, 1:-1]
    )
    return float(lap.var())


def analyze_image_quality(image_bytes: bytes) -> dict[str, Any]:
    """Analyze an image and return quality metrics, issues, and a retake hint."""
    report: dict[str, Any] = {
        "valid": False,
        "width": 0,
        "height": 0,
        "bytes": len(image_bytes or b""),
        "brightness": None,
        "contrast": None,
        "blur_variance": None,
        "is_blurry": False,
        "is_low_light": False,
        "is_overexposed": False,
        "is_low_resolution": False,
        "issues": [],
        "quality_score": None,
        "retake_recommended": False,
    }
    if not image_bytes:
        report["issues"].append("empty_file")
        report["retake_recommended"] = True
        return report
    if Image is None:
        # No Pillow: fall back to a conservative size check only.
        report["valid"] = len(image_bytes) >= 512
        if not report["valid"]:
            report["issues"].append("file_too_small")
            report["retake_recommended"] = True
        return report
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.load()
            width, height = img.size
            gray = img.convert("L")
            if max(width, height) > 512:
                gray.thumbnail((512, 512))
            raw = gray.tobytes()
            pixels = memoryview(raw)
            count = len(pixels) or 1
            mean = sum(pixels) / count
            variance = sum((p - mean) ** 2 for p in pixels) / count
            contrast = variance ** 0.5
            blur_var = _laplacian_variance(gray)
    except (UnidentifiedImageError, OSError, ValueError):
        report["issues"].append("corrupt_or_unreadable")
        return report

    report.update(
        {
            "valid": True,
            "width": int(width),
            "height": int(height),
            "brightness": round(float(mean), 2),
            "contrast": round(float(contrast), 2),
            "blur_variance": round(float(blur_var), 2) if blur_var >= 0 else None,
        }
    )
    issues: list[str] = list(report["issues"])
    if width < MIN_WIDTH or height < MIN_HEIGHT:
        report["is_low_resolution"] = True
        issues.append("low_resolution")
    if mean < MIN_BRIGHTNESS:
        report["is_low_light"] = True
        issues.append("low_light")
    elif mean > MAX_BRIGHTNESS:
        report["is_overexposed"] = True
        issues.append("overexposed")
    if contrast < MIN_CONTRAST:
        issues.append("low_contrast")
    if blur_var >= 0 and blur_var < MAX_BLUR_VARIANCE:
        report["is_blurry"] = True
        issues.append("blurry")

    score = 100.0
    if report["is_low_resolution"]:
        score -= 25.0
    if report["is_low_light"] or report["is_overexposed"]:
        score -= 25.0
    if contrast < MIN_CONTRAST:
        score -= 15.0
    if report["is_blurry"]:
        score -= 30.0
    score = max(0.0, min(100.0, score))
    report["issues"] = issues
    report["quality_score"] = round(score, 1)
    report["retake_recommended"] = score < LOW_QUALITY_SCORE
    return report


def quality_warnings(report: dict[str, Any] | None) -> list[str]:
    """Human-readable warnings derived from a quality report."""
    if not report:
        return []
    messages = {
        "blurry": "The photo looks blurry. Hold the camera steady and tap to focus.",
        "low_light": "The photo is dark. Move to a brighter place or turn on the light.",
        "overexposed": "The photo is too bright. Avoid direct glare on the items.",
        "low_resolution": "The photo is small. Use a higher resolution camera setting.",
        "low_contrast": "The photo has low contrast. Separate items from the background.",
        "corrupt_or_unreadable": "The file could not be decoded as an image.",
    }
    return [messages[issue] for issue in (report.get("issues") or []) if issue in messages]
