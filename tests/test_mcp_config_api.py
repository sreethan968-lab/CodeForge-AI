"""Tests for the safe read-only MCP status endpoint."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.api.mcp import router


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_mcp_config_defaults_to_disabled_local_stdio(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CODEFORGE_MCP_ENABLED", raising=False)
    monkeypatch.delenv("CODEFORGE_MCP_TRANSPORT", raising=False)
    monkeypatch.delenv("CODEFORGE_MCP_REPOSITORIES", raising=False)

    config = client.get("/mcp/config").json()

    assert config["enabled"] is False
    assert config["transport"] == "stdio"
    assert config["auth_required"] is False
    assert config["remote_allowed"] is False
    assert config["authorized_repository_count"] == 0
    assert config["read_only"] is True
    assert config["managed_by_app"] is False
    assert len(config["tools"]) == 8
    serialized = str(config).lower()
    assert "api_token" not in serialized
    assert "authorization" not in serialized


def test_mcp_config_reports_http_auth_and_allowlist_count(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CODEFORGE_MCP_ENABLED", "true")
    monkeypatch.setenv("CODEFORGE_MCP_TRANSPORT", "streamable-http")
    monkeypatch.setenv("CODEFORGE_MCP_ALLOW_REMOTE", "true")
    monkeypatch.setenv("CODEFORGE_MCP_REPOSITORIES", "repo-a, repo-b")

    config = client.get("/mcp/config").json()

    assert config["enabled"] is True
    assert config["transport"] == "streamable-http"
    assert config["auth_required"] is True
    assert config["remote_allowed"] is True
    assert config["authorized_repository_count"] == 2
    assert config["repository_allowlist_configured"] is True