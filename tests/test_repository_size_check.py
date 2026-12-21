"""Repository size-check tests with mocked GitHub metadata requests."""

import logging
from types import SimpleNamespace

import httpx
import pytest

from app.services import repository_service


REPO_API_URL = "https://api.github.com/repos/owner/repo"
TOKEN = "unit-test-placeholder-token"


def _response(
    status_code: int,
    *,
    headers: dict[str, str] | None = None,
    json_body: dict | None = None,
) -> httpx.Response:
    request = httpx.Request("GET", REPO_API_URL)
    if json_body is not None:
        return httpx.Response(status_code, headers=headers, json=json_body, request=request)
    return httpx.Response(status_code, headers=headers, request=request)


@pytest.fixture
def configure(monkeypatch):
    def apply(*, token: str = "", max_mb: int = 100) -> None:
        fake = SimpleNamespace(
            github_token=token,
            max_repository_size_mb=max_mb,
            import_timeout_seconds=120,
        )
        monkeypatch.setattr(repository_service, "settings", fake)

    return apply


def _mock_get(monkeypatch, response: httpx.Response) -> dict:
    captured: dict = {}

    def fake_get(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        captured["calls"] = captured.get("calls", 0) + 1
        return response

    monkeypatch.setattr(repository_service.httpx, "get", fake_get)
    return captured


def test_unauthenticated_metadata_request_has_no_auth_header(monkeypatch, configure):
    configure(token="")
    captured = _mock_get(monkeypatch, _response(200, json_body={"size": 10}))

    repository_service.check_repository_size("owner", "repo")

    headers = captured["kwargs"]["headers"]
    assert captured["url"] == REPO_API_URL
    assert "Authorization" not in headers
    assert headers["Accept"] == "application/vnd.github+json"
    assert headers["User-Agent"] == "CodeForge-AI"
    assert headers["X-GitHub-Api-Version"] == repository_service.GITHUB_API_VERSION
    assert captured["kwargs"]["follow_redirects"] is False


def test_authenticated_metadata_request_sends_bearer_token(monkeypatch, configure):
    configure(token=TOKEN)
    captured = _mock_get(monkeypatch, _response(200, json_body={"size": 10}))

    repository_service.check_repository_size("owner", "repo")

    assert captured["kwargs"]["headers"]["Authorization"] == f"Bearer {TOKEN}"


def test_primary_rate_limit_403_uses_reset_header(monkeypatch, configure):
    configure(token=TOKEN)
    monkeypatch.setattr(repository_service.time, "time", lambda: 1_000_000)
    _mock_get(
        monkeypatch,
        _response(
            403,
            headers={
                "x-ratelimit-remaining": "0",
                "x-ratelimit-reset": "1000120",
            },
        ),
    )

    with pytest.raises(ValueError) as error:
        repository_service.check_repository_size("owner", "repo")

    message = str(error.value)
    assert "GitHub temporarily refused the repository size check." in message
    assert "rate limit is exhausted" in message
    assert "try again in 120 seconds" in message


def test_secondary_rate_limit_403_uses_retry_after_header(monkeypatch, configure):
    configure()
    _mock_get(monkeypatch, _response(403, headers={"retry-after": "30"}))

    with pytest.raises(ValueError) as error:
        repository_service.check_repository_size("owner", "repo")

    assert "Try again in 30 seconds." in str(error.value)


def test_rate_limit_429_without_headers_returns_base_message(monkeypatch, configure):
    configure()
    _mock_get(monkeypatch, _response(429))

    with pytest.raises(ValueError) as error:
        repository_service.check_repository_size("owner", "repo")

    assert str(error.value) == "GitHub temporarily refused the repository size check."


def test_rate_limit_with_remaining_zero_and_no_reset(monkeypatch, configure):
    configure()
    _mock_get(monkeypatch, _response(429, headers={"x-ratelimit-remaining": "0"}))

    with pytest.raises(ValueError) as error:
        repository_service.check_repository_size("owner", "repo")

    assert "try again after it resets" in str(error.value)


def test_rate_limit_is_not_retried(monkeypatch, configure):
    configure()
    captured = _mock_get(monkeypatch, _response(403))

    with pytest.raises(ValueError):
        repository_service.check_repository_size("owner", "repo")

    assert captured["calls"] == 1


def test_404_reports_not_found(monkeypatch, configure):
    configure()
    _mock_get(monkeypatch, _response(404))

    with pytest.raises(ValueError, match="not found"):
        repository_service.check_repository_size("owner", "repo")


def test_other_status_reports_unable_to_validate(monkeypatch, configure):
    configure()
    _mock_get(monkeypatch, _response(500))

    with pytest.raises(ValueError, match="Unable to validate the GitHub repository size."):
        repository_service.check_repository_size("owner", "repo")


def test_timeout_reports_unable_to_validate(monkeypatch, configure):
    configure()

    def fake_get(url, **kwargs):
        raise httpx.ConnectTimeout("timed out", request=httpx.Request("GET", REPO_API_URL))

    monkeypatch.setattr(repository_service.httpx, "get", fake_get)

    with pytest.raises(ValueError, match="Unable to validate the GitHub repository size."):
        repository_service.check_repository_size("owner", "repo")


def test_invalid_size_metadata_is_rejected(monkeypatch, configure):
    configure()
    _mock_get(monkeypatch, _response(200, json_body={"size": "huge"}))

    with pytest.raises(ValueError, match="invalid repository size metadata"):
        repository_service.check_repository_size("owner", "repo")


def test_size_limit_is_preserved(monkeypatch, configure):
    configure(max_mb=100)
    _mock_get(monkeypatch, _response(200, json_body={"size": 100 * 1024}))

    repository_service.check_repository_size("owner", "repo")

    _mock_get(monkeypatch, _response(200, json_body={"size": 100 * 1024 + 1}))
    with pytest.raises(ValueError, match="exceeds the 100 MB import limit"):
        repository_service.check_repository_size("owner", "repo")


def test_token_is_never_logged_or_returned(monkeypatch, configure, caplog):
    configure(token=TOKEN)
    _mock_get(
        monkeypatch,
        _response(
            403,
            headers={
                "x-ratelimit-remaining": "0",
                "x-ratelimit-reset": "1000120",
            },
        ),
    )

    with caplog.at_level(logging.WARNING, logger="app.services.repository_service"):
        with pytest.raises(ValueError) as error:
            repository_service.check_repository_size("owner", "repo")

    message = str(error.value)
    assert TOKEN not in message
    assert "status=403" in caplog.text
    assert "x-ratelimit-remaining=0" in caplog.text
    assert TOKEN not in caplog.text


def test_api_error_detail_never_returns_token(monkeypatch, configure):
    from fastapi.testclient import TestClient

    from app.api import repositories as repository_api
    from app.main import app

    configure(token=TOKEN)
    _mock_get(monkeypatch, _response(403, headers={"x-ratelimit-remaining": "0"}))
    monkeypatch.setattr(
        repository_api,
        "import_repository",
        repository_service.import_repository,
    )

    response = TestClient(app).post(
        "/repositories/import",
        json={"url": "https://github.com/owner/repo"},
    )

    assert response.status_code == 400
    assert "temporarily refused the repository size check" in response.json()["detail"]
    assert TOKEN not in response.text


def test_clone_url_never_contains_token(monkeypatch, configure, tmp_path):
    configure(token=TOKEN)
    monkeypatch.setattr(repository_service, "WORKSPACE", tmp_path)
    monkeypatch.setattr(
        repository_service,
        "check_repository_size",
        lambda owner, repo: None,
    )
    captured: dict = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["env"] = kwargs["env"]
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(repository_service.subprocess, "run", fake_run)

    repository_service.clone_repository("https://github.com/owner/repo")

    command_text = " ".join(captured["command"])
    assert TOKEN not in command_text
    assert "https://github.com/owner/repo.git" in captured["command"]
    assert captured["env"]["GIT_TERMINAL_PROMPT"] == "0"
    assert captured["env"]["GIT_ALLOW_PROTOCOL"] == "https"
