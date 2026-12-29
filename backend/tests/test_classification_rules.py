import json
import uuid
from unittest.mock import patch

from app.config import settings
from app.services.waste_service import _apply_strict_bin_override


def _signup_headers(client):
    email = f"cls-{uuid.uuid4().hex[:8]}@example.com"
    res = client.post(
        "/api/auth/signup",
        json={"name": "Classify User", "email": email, "password": "password123"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def _fake_cls(item_name, material, category, confidence=0.9):
    return json.dumps(
        {
            "needs_retake": False,
            "retake_message": None,
            "items": [
                {
                    "item_name": item_name,
                    "material": material,
                    "category": category,
                    "confidence": confidence,
                    "explanation": "rule test",
                    "disposal_steps": ["Dispose safely"],
                    "recycling_reuse_tips": [],
                    "waste_reduction_tip": "Reduce waste",
                }
            ],
        }
    )


def test_deterministic_bin_overrides_fix_llm_mistakes():
    greasy = {"item_name": "Greasy pizza box", "material": "cardboard", "category": "recyclable"}
    out = _apply_strict_bin_override(greasy, "greasy pizza box cardboard", "en")
    assert out["category"] == "residual"

    battery = {"item_name": "AA battery", "material": "metal", "category": "recyclable"}
    out = _apply_strict_bin_override(battery, "aa battery", "en")
    assert out["category"] == "electronic" and out["is_ewaste"] is True

    wrapper = {"item_name": "Chips packet", "material": "foil", "category": "recyclable"}
    out = _apply_strict_bin_override(wrapper, "chips wrapper multilayer", "en")
    assert out["category"] == "residual" and out["material_group"] == "plastic"

    peel = {"item_name": "Banana peel", "material": "plastic", "category": "residual"}
    out = _apply_strict_bin_override(peel, "banana peel", "en")
    assert out["category"] == "biodegradable" and out["material_group"] == "organic"

    medicine = {"item_name": "Expired medicine", "material": "plastic", "category": "residual"}
    out = _apply_strict_bin_override(medicine, "expired medicine", "en")
    assert out["category"] == "hazardous"

    broken = {"item_name": "Broken glass bottle", "material": "glass", "category": "recyclable", "safety_warning": None}
    out = _apply_strict_bin_override(broken, "broken glass bottle", "en")
    assert out["category"] == "recyclable"
    assert out["safety_warning"]

    # A clean item is left untouched.
    jar = {"item_name": "Clean glass jar", "material": "glass", "category": "recyclable"}
    assert _apply_strict_bin_override(jar, "clean glass jar", "en")["category"] == "recyclable"


def test_text_classify_applies_safety_rules_and_returns_rag_provenance(client):
    headers = _signup_headers(client)
    fake = _fake_cls("Greasy pizza box", "cardboard", "recyclable", confidence=0.88)
    with patch("app.services.waste_service.llm_service.chat_text", return_value=fake):
        res = client.post(
            "/api/classify/text",
            json={"text": "greasy pizza box", "language": "en"},
            headers=headers,
        )
    assert res.status_code == 200
    body = res.json()
    assert body["items"][0]["category"] == "residual"
    assert body["id"]
    assert body["rag_sources"], "classification must cite retrieved rule chunks"
    assert body["rag_sources"][0]["chunk_id"]
    assert body["rag_sources"][0]["verified"] is True

    # Stored record is visible only to the owner.
    history = client.get("/api/history", headers=headers)
    assert history.json()["count"] == 1
    assert history.json()["items"][0]["primary_category"] == "residual"
    other = _signup_headers(client)
    assert client.get("/api/history", headers=other).json()["count"] == 0
    assert client.delete(f"/api/history/{body['id']}", headers=other).status_code == 404


def test_text_classify_off_topic_is_not_persisted(client):
    headers = _signup_headers(client)
    fake = json.dumps(
        {
            "needs_retake": True,
            "retake_message": "This is not a waste item. Please describe a waste item.",
            "items": [],
        }
    )
    with patch("app.services.waste_service.llm_service.chat_text", return_value=fake):
        res = client.post(
            "/api/classify/text",
            json={"text": "who won the cricket match yesterday", "language": "en"},
            headers=headers,
        )
    assert res.status_code == 200
    assert res.json()["needs_retake"] is True
    assert res.json()["items"] == []
    assert res.json()["id"] is None
    assert client.get("/api/history", headers=headers).json()["count"] == 0


def test_text_classify_rejects_malformed_llm_json_as_502(client):
    from app.services.llm_service import LLMCallError

    headers = _signup_headers(client)
    with patch(
        "app.services.waste_service.llm_service.chat_text",
        side_effect=LLMCallError("upstream returned unreadable text"),
    ):
        res = client.post(
            "/api/classify/text",
            json={"text": "plastic bottle", "language": "en"},
            headers=headers,
        )
    assert res.status_code == 502
    assert client.get("/api/history", headers=headers).json()["count"] == 0


def test_classify_image_rejects_corrupt_signature_and_oversized_file(client, monkeypatch):
    headers = _signup_headers(client)

    corrupt = client.post(
        "/api/classify/image",
        files={"file": ("fake.png", b"definitely not a png", "image/png")},
        data={"language": "en"},
        headers=headers,
    )
    assert corrupt.status_code == 400

    empty = client.post(
        "/api/classify/image",
        files={"file": ("empty.jpg", b"", "image/jpeg")},
        data={"language": "en"},
        headers=headers,
    )
    assert empty.status_code == 400

    monkeypatch.setattr(settings, "max_image_mb", 0.000001)
    big = client.post(
        "/api/classify/image",
        files={"file": ("big.jpg", b"\xff\xd8\xff\xe0" + b"0" * 4096, "image/jpeg")},
        data={"language": "en"},
        headers=headers,
    )
    assert big.status_code == 413
    assert client.get("/api/history", headers=headers).json()["count"] == 0
