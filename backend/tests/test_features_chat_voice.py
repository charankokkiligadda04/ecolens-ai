import json
from unittest.mock import patch


def test_history_summary_and_user_isolation(client, auth_headers):
    # Second user must NEVER see first user's history/chats
    other_res = client.post(
        "/api/auth/signup",
        json={"name": "Other User", "email": "other@ecolens.test", "password": "password123"},
    )
    other_headers = {"Authorization": f"Bearer {other_res.json()['token']}"}

    fake_cls = json.dumps(
        {
            "needs_retake": False,
            "items": [
                {
                    "item_name": "Clean glass jar",
                    "material": "glass",
                    "category": "recyclable",
                    "confidence": 0.96,
                    "explanation": "Clean container glass is endlessly recyclable.",
                    "disposal_steps": ["Rinse and dry", "Place in Blue Bin"],
                    "recycling_reuse_tips": ["Reuse for spices or grains"],
                }
            ],
        }
    )
    with patch("app.services.waste_service.llm_service.chat_text", return_value=fake_cls):
        cls_res = client.post(
            "/api/classify/text", json={"text": "clean jam glass jar"}, headers=auth_headers
        )
    assert cls_res.status_code == 200
    record_id = cls_res.json()["id"]

    # Owner sees 1 item, other user sees 0 items!
    assert client.get("/api/history", headers=auth_headers).json()["count"] == 1
    assert client.get("/api/history", headers=other_headers).json()["count"] == 0

    summary = client.get("/api/summary", params={"period": "weekly"}, headers=auth_headers)
    assert summary.status_code == 200
    assert summary.json()["total_items"] == 1
    assert summary.json()["diversion_rate"] == 100.0

    # Multi-turn Eco-Chat linked to the scanned jar
    with patch(
        "app.services.chat_service.llm_service.chat_text",
        return_value="Yes! Remove the metal lid and recycle them separately.",
    ):
        chat_res = client.post(
            "/api/chat",
            json={
                "message": "Can I recycle the lid too?",
                "language": "en",
                "classification_id": record_id,
                "input_mode": "voice",
            },
            headers=auth_headers,
        )
    assert chat_res.status_code == 200
    assert chat_res.json()["linked_item"] == "Clean glass jar"
    session_id = chat_res.json()["session_id"]

    # Other user cannot read or delete owner's chat session or history
    assert client.get(f"/api/chat/sessions/{session_id}", headers=other_headers).status_code == 404
    assert client.delete(f"/api/history/{record_id}", headers=other_headers).status_code == 404

    sess = client.get(f"/api/chat/sessions/{session_id}", headers=auth_headers)
    assert sess.status_code == 200
    assert len(sess.json()["messages"]) == 2
    assert sess.json()["messages"][0]["input_mode"] == "voice"

    assert client.delete(f"/api/history/{record_id}", headers=auth_headers).status_code == 200


def test_quiz_hides_answers_and_scores_submission(client, auth_headers):
    fake_quiz = json.dumps(
        {
            "title": "Bin Basics",
            "questions": [
                {
                    "id": 1,
                    "question": "Which bin for banana peel?",
                    "options": ["Green", "Blue", "Red", "Grey"],
                    "correct_index": 0,
                    "explanation": "Banana peels are biodegradable wet waste.",
                },
                {
                    "id": 2,
                    "question": "Which bin for old phone battery?",
                    "options": ["Green", "Blue", "Orange/E-Waste", "Grey"],
                    "correct_index": 2,
                    "explanation": "Batteries are e-waste.",
                },
                {
                    "id": 3,
                    "question": "Clean PET bottle goes to?",
                    "options": ["Green", "Blue", "Red", "Grey"],
                    "correct_index": 1,
                    "explanation": "PET bottles are recyclable.",
                },
            ],
        }
    )
    with patch("app.services.waste_service.llm_service.chat_text", return_value=fake_quiz):
        gen = client.post(
            "/api/quiz/generate",
            json={"topic": "bins", "num_questions": 3},
            headers=auth_headers,
        )
    assert gen.status_code == 200
    data = gen.json()
    assert "correct_index" not in data["questions"][0]

    sub = client.post(
        "/api/quiz/submit",
        json={
            "quiz_id": data["quiz_id"],
            "answers": [
                {"question_id": 1, "selected_index": 0},
                {"question_id": 2, "selected_index": 2},
                {"question_id": 3, "selected_index": 0},
            ],
        },
        headers=auth_headers,
    )
    assert sub.status_code == 200
    assert sub.json()["score"] == 2
    assert sub.json()["total"] == 3


def test_voice_transcribe_mocked_telugu(client, auth_headers):
    with patch(
        "app.services.voice_service.llm_service.transcribe_audio",
        return_value="ప్లాస్టిక్ బాటిల్ ఏ డబ్బాలో వేయాలి?",
    ):
        res = client.post(
            "/api/voice/transcribe",
            files={"file": ("query.webm", b"fake-audio-bytes", "audio/webm")},
            data={"language": "te"},
            headers=auth_headers,
        )
    assert res.status_code == 200
    assert res.json()["language"] == "te"
    assert "ప్లాస్టిక్" in res.json()["text"]
