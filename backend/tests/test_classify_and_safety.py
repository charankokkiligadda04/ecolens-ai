import json
from unittest.mock import patch


def test_private_endpoints_require_auth(client):
    assert client.post("/api/classify/text", json={"text": "plastic bottle"}).status_code == 401
    assert client.get("/api/history").status_code == 401
    assert client.get("/api/summary").status_code == 401
    assert client.get("/api/chat/sessions").status_code == 401
    assert client.get("/api/plans").status_code == 401
    assert client.get("/api/quiz/history").status_code == 401


def test_missing_groq_key_returns_503_not_fake_data(client, auth_headers):
    res = client.post(
        "/api/classify/text",
        json={"text": "plastic bottle", "language": "en"},
        headers=auth_headers,
    )
    assert res.status_code == 503
    assert res.json()["code"] == "GROQ_KEY_MISSING"


def test_invalid_image_type_rejected(client, auth_headers):
    res = client.post(
        "/api/classify/image",
        files={"file": ("doc.txt", b"not an image", "text/plain")},
        data={"language": "en"},
        headers=auth_headers,
    )
    assert res.status_code == 400


def test_image_classify_unseen_ewaste_forces_safety_warning(client, auth_headers):
    fake_detect = json.dumps(
        {
            "needs_retake": False,
            "retake_message": None,
            "detected": [{"item_name": "Swollen phone battery", "material": "e-waste", "condition": "swollen"}],
        }
    )
    fake_cls = json.dumps(
        {
            "needs_retake": False,
            "retake_message": None,
            "items": [
                {
                    "item_name": "Swollen phone battery",
                    "material": "e-waste",
                    "category": "e-waste",
                    "confidence": 0.94,
                    "explanation": "Contains lithium-ion cells and heavy metals.",
                    "disposal_steps": ["Tape terminals", "Drop at authorized e-waste center"],
                    "recycling_reuse_tips": ["Never pierce or reuse swollen batteries"],
                    "waste_reduction_tip": "Use certified chargers to extend battery life.",
                    "is_ewaste": True,
                    "safety_warning": None,
                }
            ],
        }
    )
    with patch("app.services.waste_service.llm_service.analyze_image", return_value=fake_detect), patch(
        "app.services.waste_service.llm_service.chat_text", return_value=fake_cls
    ):
        res = client.post(
            "/api/classify/image",
            files={"file": ("battery.jpg", b"\xff\xd8\xff\xe0fakejpeg", "image/jpeg")},
            data={"language": "en"},
            headers=auth_headers,
        )
    assert res.status_code == 200
    body = res.json()
    assert body["id"] is not None
    item = body["items"][0]
    assert item["category"] == "electronic"
    assert item["is_ewaste"] is True
    assert item["safety_warning"]


def test_image_classify_blurry_photo_requests_retake(client, auth_headers):
    fake_detect = json.dumps(
        {
            "needs_retake": True,
            "retake_message": "Photo is blurry. Please retake in better lighting.",
            "detected": [],
        }
    )
    with patch("app.services.waste_service.llm_service.analyze_image", return_value=fake_detect):
        res = client.post(
            "/api/classify/image",
            files={"file": ("blur.png", b"\x89PNG\r\n\x1a\nfakepng", "image/png")},
            data={"language": "en"},
            headers=auth_headers,
        )
    assert res.status_code == 200
    assert res.json()["needs_retake"] is True
    assert res.json()["items"] == []
