from fastapi.testclient import TestClient

from service.main import app

client = TestClient(app)


def test_health_needs_no_key():
    assert client.get("/health").json() == {"status": "ok"}


def test_classify_rejects_missing_key(monkeypatch):
    monkeypatch.setenv("MODEL_API_KEY", "secret")
    response = client.post("/classify", json={"text": "hello"})
    assert response.status_code == 401


def test_classify_accepts_key(monkeypatch):
    monkeypatch.setenv("MODEL_API_KEY", "secret")
    response = client.post("/classify", json={"text": "hello"}, headers={"X-API-Key": "secret"})
    assert response.status_code == 501  # authorised, but not built yet