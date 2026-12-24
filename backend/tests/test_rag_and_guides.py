from app.services.rag_service import rag_service


def test_rag_retrieves_greasy_pizza_and_ewaste_rules(client):
    pizza_hits = rag_service.search("greasy pizza box cardboard")
    assert len(pizza_hits) > 0
    combined = " ".join(h["full_content"].lower() for h in pizza_hits)
    assert "pizza" in combined or "greasy" in combined

    battery_hits = rag_service.search("old lithium ion phone battery swollen fire")
    assert len(battery_hits) > 0
    bat_text = " ".join(h["full_content"].lower() for h in battery_hits)
    assert "battery" in bat_text or "e-waste" in bat_text


def test_guides_endpoints(client):
    res = client.get("/api/guides")
    assert res.status_code == 200
    keys = {g["key"] for g in res.json()["guides"]}
    assert {"plastic", "paper", "metal", "glass", "organic", "electronic"} <= keys

    plastic = client.get("/api/guides/plastic")
    assert plastic.status_code == 200
    assert len(plastic.json()["sections"]) >= 2

    missing = client.get("/api/guides/uranium")
    assert missing.status_code == 404
