import io
import json
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFilter

from app.services.image_quality import analyze_image_quality, quality_warnings
from app.services.vision_engine import (
    calibrate_confidence,
    fuse_segmentations,
    snap_polygon_to_bbox,
    uncertainty_fields,
    yolo_provider,
)


def _checkerboard_png(size=(640, 480)) -> bytes:
    img = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(img)
    step = 16
    for y in range(0, size[1], step):
        for x in range(0, size[0], step):
            if (x // step + y // step) % 2 == 0:
                draw.rectangle([x, y, x + step, y + step], fill=(20, 20, 20))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_quality_check_flags_blur_low_light_and_corrupt():
    sharp = analyze_image_quality(_checkerboard_png())
    assert sharp["valid"] is True
    assert sharp["width"] == 640 and sharp["height"] == 480
    assert "blurry" not in sharp["issues"]
    assert sharp["quality_score"] >= 50

    blurred_img = Image.open(io.BytesIO(_checkerboard_png())).filter(ImageFilter.GaussianBlur(6))
    buf = io.BytesIO()
    blurred_img.save(buf, format="PNG")
    blurred = analyze_image_quality(buf.getvalue())
    assert blurred["valid"] is True
    assert blurred["blur_variance"] < sharp["blur_variance"]
    assert "blurry" in blurred["issues"]

    dark_img = Image.new("RGB", (640, 480), (5, 5, 5))
    buf = io.BytesIO()
    dark_img.save(buf, format="PNG")
    dark = analyze_image_quality(buf.getvalue())
    assert dark["is_low_light"] is True
    assert any("dark" in w.lower() for w in quality_warnings(dark))

    corrupt = analyze_image_quality(b"not an image")
    assert corrupt["valid"] is False
    assert "corrupt_or_unreadable" in corrupt["issues"]


def test_confidence_calibration_and_uncertainty():
    assert calibrate_confidence(0.9, temperature=1.0) == 0.9
    softened = calibrate_confidence(0.9, temperature=2.0)
    assert 0.5 < softened < 0.9
    sharpened = calibrate_confidence(0.9, temperature=0.5)
    assert sharpened > 0.9

    high = uncertainty_fields(0.92)
    assert high["confidence_level"] == "high"
    assert high["is_uncertain"] is False
    low = uncertainty_fields(0.3)
    assert low["confidence_level"] == "low"
    assert low["is_uncertain"] is True and low["is_unknown"] is True


def test_polygon_alignment_and_hybrid_fusion():
    box = [10, 10, 50, 50]
    poly = [[0, 0], [60, 0], [60, 60], [0, 60]]
    snapped = snap_polygon_to_bbox(poly, box)
    assert snapped is not None
    assert all(10 <= x <= 50 and 10 <= y <= 50 for x, y in snapped)
    assert snap_polygon_to_bbox([[0, 0], [0, 0], [0, 0]], box) is None

    a = [{"item_name": "bottle", "bbox": [0, 0, 20, 20], "confidence": 0.6, "source": "roboflow"}]
    b = [
        {"item_name": "bottle", "bbox": [1, 1, 19, 19], "confidence": 0.9, "source": "yolo"},
        {"item_name": "can", "bbox": [60, 60, 80, 80], "confidence": 0.7, "source": "yolo"},
    ]
    fused = fuse_segmentations(a, b, iou_threshold=0.45)
    names = sorted(i["item_name"] for i in fused)
    assert names == ["bottle", "can"]
    bottle = next(i for i in fused if i["item_name"] == "bottle")
    assert bottle["source"] == "yolo"  # higher confidence wins duplicate


def test_yolo_provider_not_configured_and_health_fields(client):
    items, status = yolo_provider.detect(b"fake")
    assert items == []
    assert status == "not_configured"
    body = client.get("/health").json()
    assert body["yolo_configured"] is False
    assert body["rate_limiter_backend"] in ("memory", "redis")
    assert client.get("/health/live").status_code == 200
    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"


def test_classify_image_returns_quality_and_uncertainty_fields(client, auth_headers):
    fake_detect = json.dumps(
        {
            "is_waste_related": True,
            "needs_retake": False,
            "detected": [
                {
                    "item_name": "Plastic bottle",
                    "material": "plastic",
                    "condition": "clean",
                    "point": [30, 40],
                    "bbox": [20, 20, 40, 60],
                }
            ],
        }
    )
    fake_cls = json.dumps(
        {
            "needs_retake": False,
            "items": [
                {
                    "id": 1,
                    "item_name": "Plastic bottle",
                    "material": "plastic",
                    "category": "recyclable",
                    "confidence": 0.55,
                    "explanation": "Clean PET bottle is recyclable.",
                    "disposal_steps": ["Empty and rinse", "Place in blue bin"],
                    "recycling_reuse_tips": ["Refill as needed"],
                }
            ],
        }
    )
    with patch("app.services.waste_service.llm_service.analyze_image", return_value=fake_detect), patch(
        "app.services.waste_service.llm_service.chat_text", return_value=fake_cls
    ):
        res = client.post(
            "/api/classify/image",
            files={"file": ("photo.png", _checkerboard_png(), "image/png")},
            data={"language": "en"},
            headers=auth_headers,
        )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["image_quality"]["valid"] is True
    assert body["image_quality"]["width"] == 640
    assert isinstance(body["quality_warnings"], list)
    item = body["items"][0]
    assert item["confidence_level"] in ("medium", "low")
    assert item["uncertainty"] is not None
    assert item["is_uncertain"] is True
