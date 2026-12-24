def test_health_and_metrics(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["rag_chunks"] > 10
    assert body["db_mode"] == "memory"
    assert set(body["supported_languages"].keys()) >= {"en", "te", "hi"}

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    text = metrics.text
    assert "http_request" in text
    assert "llm_request_duration_seconds" in text
    assert "llm_tokens_total" in text
    assert "llm_errors_total" in text


def test_root_endpoint(client):
    res = client.get("/")
    assert res.status_code == 200
    assert res.json()["docs"] == "/docs"
