"""Health, readiness, and Render runtime/privacy configuration tests."""

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from app.core import database
from app.main import app


def test_health_and_ready_use_temporary_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "codeforge.db")
    database.initialize_database()

    client = TestClient(app)
    health = client.get("/health")
    ready = client.get("/ready")

    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "database": "ok"}


def test_ready_returns_503_when_database_is_unavailable(tmp_path, monkeypatch):
    blocker = tmp_path / "database-is-directory"
    blocker.mkdir()
    monkeypatch.setattr(database, "DATABASE_PATH", blocker)

    response = TestClient(app).get("/ready")

    assert response.status_code == 503
    assert response.json()["detail"]["database"] == "unavailable"


def test_ready_returns_503_when_schema_is_incomplete(tmp_path, monkeypatch):
    database_path = tmp_path / "empty.db"
    connection = sqlite3.connect(database_path)
    connection.close()
    monkeypatch.setattr(database, "DATABASE_PATH", database_path)

    response = TestClient(app).get("/ready")

    assert response.status_code == 503
    assert response.json()["detail"]["database"] == "unavailable"


def test_render_runtime_and_privacy_defaults():
    config = Path("render.yaml").read_text(encoding="utf-8")

    assert "PYTHON_VERSION\n        value: \"3.13.15\"" in config
    assert "pythonVersion" not in config
    assert "healthCheckPath: /ready" in config
    assert "EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA" in config
    assert 'value: "true"' in config
    assert "LLM_PROVIDER\n        value: none" in config
    assert "EMBEDDING_PROVIDER\n        value: none" in config
    assert "codeforge-ai-api-jqs7.onrender.com" in config
    assert "codeforge-ai-demo-jqs7.onrender.com" in config
    assert "CODEFORGE_MCP_ENABLED" not in config
    assert "OLLAMA_URL" not in config
    assert "OPENAI_API_KEY" not in config