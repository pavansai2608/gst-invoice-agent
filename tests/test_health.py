import pytest
from fastapi.testclient import TestClient

from backend.api import main


@pytest.fixture
def client():
    with TestClient(main.create_app()) as test_client:
        yield test_client


def test_health_ok_when_database_up(client, monkeypatch):
    monkeypatch.setattr(main, "database_is_up", lambda engine: True)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "up"}


def test_health_503_when_database_unreachable(client):
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "down"}


def test_cors_allows_only_configured_origin(client):
    allowed = client.get("/health", headers={"Origin": "http://allowed.test"})
    other = client.get("/health", headers={"Origin": "http://other.test"})
    assert allowed.headers["access-control-allow-origin"] == "http://allowed.test"
    assert "access-control-allow-origin" not in other.headers
