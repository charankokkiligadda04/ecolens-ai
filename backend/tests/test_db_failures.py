import pytest

import app.db as db_module
from app.config import settings
from app.db import Database, DatabaseUnavailableError, db


def test_production_mongo_failure_marks_db_unavailable(monkeypatch):
    import pymongo

    def boom(*args, **kwargs):
        raise RuntimeError("atlas unreachable")

    monkeypatch.setattr(settings, "mongodb_uri", "mongodb://example.invalid/db")
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(pymongo, "MongoClient", boom)

    database = Database()
    assert database.mode == "unavailable"
    with pytest.raises(DatabaseUnavailableError):
        database.get_user_by_email("someone@example.com")
    with pytest.raises(DatabaseUnavailableError):
        database.save_classification({"client_id": "user-1", "primary_category": "residual"})


def test_development_mongo_failure_falls_back_to_memory(monkeypatch):
    import pymongo

    def boom(*args, **kwargs):
        raise RuntimeError("atlas unreachable")

    monkeypatch.setattr(settings, "mongodb_uri", "mongodb://example.invalid/db")
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(pymongo, "MongoClient", boom)

    database = Database()
    assert database.mode == "memory"
    # Memory store still works for local development.
    uid = database.create_user("Dev", "dev-fallback@example.com", "hash", "en")
    assert database.get_user_by_id(uid) is not None


def test_mongo_retry_reconnects_once_and_preserves_unavailable_state(monkeypatch):
    database = Database.__new__(Database)
    import threading

    database._lock = threading.Lock()
    database._mem = {name: [] for name in Database.COLLECTIONS}
    database._client = object()
    database._db = object()
    database._mode = "mongodb"

    calls = {"n": 0}

    def flaky_op():
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("connection reset")
        return "ok"

    monkeypatch.setattr(Database, "reconnect", lambda self: True)
    assert database._mongo_retry(flaky_op) == "ok"
    assert calls["n"] == 2

    calls["n"] = 0

    def always_fail():
        calls["n"] += 1
        raise RuntimeError("still down")

    monkeypatch.setattr(Database, "reconnect", lambda self: False)
    with pytest.raises(RuntimeError):
        database._mongo_retry(always_fail)
    assert calls["n"] == 1


def test_api_returns_503_when_database_unavailable(client, auth_headers, monkeypatch):
    monkeypatch.setattr(db, "_mode", "unavailable")

    res = client.get("/api/history", headers=auth_headers)
    assert res.status_code == 503
    assert res.json()["code"] == "DATABASE_UNAVAILABLE"

    ready = client.get("/health/ready")
    assert ready.status_code == 503
    assert ready.json()["db"] is False


def test_classification_returns_503_during_database_outage(client, auth_headers, monkeypatch):
    def fail_save(_record):
        raise DatabaseUnavailableError("The database is temporarily unavailable.")

    monkeypatch.setattr(db_module.db, "get_user_by_id", lambda uid: {"id": uid, "name": "T", "email": "t@x.com", "password_hash": "", "token_version": 0})
    monkeypatch.setattr(db_module.db, "save_classification", fail_save)
    # Text classification calls the LLM first; make that fail with the DB error after auth passes.
    from unittest.mock import patch

    with patch("app.services.waste_service.llm_service.chat_text", side_effect=DatabaseUnavailableError("db down")):
        res = client.post("/api/classify/text", json={"text": "banana peel"}, headers=auth_headers)
    assert res.status_code == 503
    assert res.json()["code"] == "DATABASE_UNAVAILABLE"
