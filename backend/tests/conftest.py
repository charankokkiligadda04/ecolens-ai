import os
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Force lightweight deterministic RAG & memory DB during unit tests
os.environ["EMBEDDING_MODE"] = "tfidf"
os.environ["MONGODB_URI"] = ""
os.environ["GROQ_API_KEY"] = ""

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from main import app  # noqa: E402


@pytest.fixture()
def client() -> TestClient:
    with TestClient(app) as tc:
        yield tc


@pytest.fixture()
def auth_headers(client: TestClient) -> dict[str, str]:
    email = f"tester-{uuid.uuid4().hex[:8]}@ecolens.test"
    res = client.post(
        "/api/auth/signup",
        json={"name": "Test User", "email": email, "password": "password123"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['token']}"}
