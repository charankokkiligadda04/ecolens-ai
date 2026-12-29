import json
import uuid
from unittest.mock import patch


def _signup(client, prefix):
    email = f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"
    res = client.post(
        "/api/auth/signup",
        json={"name": f"{prefix} User", "email": email, "password": "password123"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_plans_posters_quizzes_are_isolated_between_users(client):
    headers_a = _signup(client, "iso-a")
    headers_b = _signup(client, "iso-b")

    fake_plan = json.dumps(
        {
            "title": "Two-bin home plan",
            "bin_setup": [
                {"bin": "Green", "color": "green", "location": "kitchen", "what_goes_in": "food scraps"}
            ],
            "daily_routine": ["Empty green bin daily"],
            "weekly_routine": ["Wash bins"],
            "monthly_ewaste_hazardous": ["Drop batteries at collection point"],
            "reduction_goals": ["Cut single-use plastics"],
            "estimated_diversion_target": "70%",
        }
    )
    fake_poster = json.dumps(
        {
            "headline": "Sort It Right",
            "subtitle": "Five bins, one planet",
            "badge_text": "EcoLens",
            "do_list": ["Rinse bottles", "Compost peels", "Tape batteries"],
            "dont_list": ["Mix e-waste", "Bag recyclables", "Burn plastic"],
            "key_stat": "70% of household waste is recyclable or compostable",
            "cta": "Start sorting today",
            "theme": "emerald",
        }
    )
    fake_quiz = json.dumps(
        {
            "title": "Segregation Basics",
            "questions": [
                {
                    "id": 1,
                    "question": "Where does a banana peel go?",
                    "options": ["Green", "Blue", "Red", "Grey"],
                    "correct_index": 0,
                    "explanation": "It is biodegradable.",
                }
            ],
        }
    )

    # User A creates a household plan
    with patch("app.services.waste_service.llm_service.chat_text", return_value=fake_plan):
        res = client.post(
            "/api/plans/household",
            json={"household_size": 3, "living_space": "apartment", "primary_waste_challenges": ["plastic"], "has_compost_interest": False},
            headers=headers_a,
        )
    assert res.status_code == 200
    plan_id = res.json()["id"]
    assert len(client.get("/api/plans", headers=headers_a).json()["plans"]) == 1
    assert client.get("/api/plans", headers=headers_b).json()["plans"] == []

    # User A creates a poster
    with patch("app.services.waste_service.llm_service.chat_text", return_value=fake_poster):
        res = client.post(
            "/api/posters/generate",
            json={"topic": "waste segregation", "audience": "households"},
            headers=headers_a,
        )
    assert res.status_code == 200
    poster_id = res.json()["id"]
    assert poster_id
    assert len(client.get("/api/posters", headers=headers_a).json()["posters"]) == 1
    assert client.get("/api/posters", headers=headers_b).json()["posters"] == []

    # User A generates a quiz; user B cannot submit answers against it.
    with patch("app.services.waste_service.llm_service.chat_text", return_value=fake_quiz):
        gen = client.post(
            "/api/quiz/generate",
            json={"topic": "segregation", "difficulty": "easy", "num_questions": 3},
            headers=headers_a,
        )
    assert gen.status_code == 200
    quiz_id = gen.json()["quiz_id"]
    assert "correct_index" not in gen.json()["questions"][0]

    stolen = client.post(
        "/api/quiz/submit",
        json={"quiz_id": quiz_id, "answers": [{"question_id": 1, "selected_index": 0}]},
        headers=headers_b,
    )
    assert stolen.status_code == 404
    assert client.get("/api/quiz/history", headers=headers_b).json()["attempts"] == []

    own = client.post(
        "/api/quiz/submit",
        json={"quiz_id": quiz_id, "answers": [{"question_id": 1, "selected_index": 0}]},
        headers=headers_a,
    )
    assert own.status_code == 200
    assert own.json()["score"] == 1
    assert len(client.get("/api/quiz/history", headers=headers_a).json()["attempts"]) == 1
    assert client.get("/api/quiz/history", headers=headers_b).json()["attempts"] == []

    # A forged X-Client-Id header must not switch the data partition.
    forged = client.get("/api/plans", headers={**headers_b, "X-Client-Id": "user-anything"})
    assert forged.status_code == 200
    assert forged.json()["plans"] == []


def test_chat_sessions_and_rag_provenance(client):
    headers_a = _signup(client, "chat-a")
    headers_b = _signup(client, "chat-b")

    with patch(
        "app.services.chat_service.llm_service.chat_text",
        return_value="Batteries are e-waste. Tape the terminals and use an authorized drop-off point.",
    ):
        res = client.post(
            "/api/chat",
            json={"message": "Where should I dispose of an old laptop battery?", "language": "en"},
            headers=headers_a,
        )
    assert res.status_code == 200
    body = res.json()
    session_id = body["session_id"]
    assert body["rag_sources"], "chat must return the retrieved chunks as provenance"
    first = body["rag_sources"][0]
    for key in ("chunk_id", "source", "section", "score", "source_url", "verified"):
        assert key in first
    assert first["chunk_id"]

    # Other user cannot read, delete, or append to this session.
    assert client.get(f"/api/chat/sessions/{session_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/chat/sessions/{session_id}", headers=headers_b).status_code == 404
    assert client.get("/api/chat/sessions", headers=headers_b).json()["sessions"] == []
    assert len(client.get("/api/chat/sessions", headers=headers_a).json()["sessions"]) == 1

    # Stored assistant message carries provenance for later inspection.
    stored = client.get(f"/api/chat/sessions/{session_id}", headers=headers_a).json()
    assert len(stored["messages"]) == 2
    assert stored["messages"][1].get("rag_sources")
    assert stored["messages"][1]["rag_sources"][0]["chunk_id"]

    assert client.delete(f"/api/chat/sessions/{session_id}", headers=headers_a).status_code == 200
    assert client.get(f"/api/chat/sessions/{session_id}", headers=headers_a).status_code == 404
