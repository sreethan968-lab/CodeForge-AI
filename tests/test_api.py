"""Endpoint tests using HTTPX against the ASGI app. No live server."""

import asyncio

from httpx import ASGITransport, AsyncClient
import pytest

from app import main
from app.main import app
from app.core.config import settings


@pytest.fixture(autouse=True)
def initialize_api_test_database() -> None:
    main.initialize_database()


def _request(
    method: str,
    path: str,
    headers: dict[str, str] | None = None,
    json: dict[str, object] | None = None,
    content: bytes | None = None,
    asgi_app=app,
):
    async def request():
        transport = ASGITransport(app=asgi_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(
                method,
                path,
                headers=headers,
                json=json,
                content=content,
            )

    return asyncio.run(request())


def _get(
    path: str,
    headers: dict[str, str] | None = None,
    asgi_app=app,
):
    return _request("GET", path, headers, asgi_app=asgi_app)


def test_root() -> None:
    response = _get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "CODEFORGE AI"
    assert body["version"] == "0.1.0"
    assert body["status"] == "ok"


def test_health() -> None:
    response = _get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_optional_api_bearer_token() -> None:
    original = settings.api_token
    object.__setattr__(settings, "api_token", "test-secret")
    try:
        missing = _get("/repositories")
        invalid = _get("/repositories", {"Authorization": "Bearer wrong"})
        valid = _get("/repositories", {"Authorization": "Bearer test-secret"})

        assert missing.status_code == 401
        assert missing.json() == {"detail": "Invalid or missing API credentials."}
        assert invalid.status_code == 401
        assert valid.status_code == 200
        assert _get("/health").status_code == 200
    finally:
        object.__setattr__(settings, "api_token", original)


def test_cookie_session_hides_token_from_browser_script() -> None:
    original = settings.api_token
    object.__setattr__(settings, "api_token", "x" * 40)
    try:
        async def request():
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport,
                base_url="http://test",
            ) as client:
                session = await client.post(
                    "/auth/session",
                    json={"token": "x" * 40},
                )
                repository_list = await client.get("/repositories")
                rejected_origin = await client.post(
                    "/repositories/import",
                    headers={"Origin": "https://attacker.example"},
                    json={"url": "https://github.com/example/project"},
                )
                return session, repository_list, rejected_origin

        session, repository_list, rejected_origin = asyncio.run(request())
        cookie = session.headers["set-cookie"].lower()
        assert session.status_code == 204
        assert "httponly" in cookie
        assert "samesite=strict" in cookie
        assert "x" * 40 not in session.text
        assert repository_list.status_code == 200
        assert rejected_origin.status_code == 403
    finally:
        object.__setattr__(settings, "api_token", original)


def test_cookie_session_rejects_bad_token() -> None:
    original = settings.api_token
    object.__setattr__(settings, "api_token", "x" * 40)
    try:
        response = _request(
            "POST",
            "/auth/session",
            json={"token": "wrong"},
        )
        assert response.status_code == 401
    finally:
        object.__setattr__(settings, "api_token", original)


def test_request_body_limit_is_enforced(monkeypatch: pytest.MonkeyPatch) -> None:
    original = settings.max_request_bytes
    object.__setattr__(settings, "max_request_bytes", 16)
    try:
        response = _request(
            "POST",
            "/repositories/import",
            headers={"Content-Type": "application/json"},
            content=b"x" * 17,
        )
        assert response.status_code == 413
    finally:
        object.__setattr__(settings, "max_request_bytes", original)


def test_rate_limit_returns_retry_after() -> None:
    from fastapi import FastAPI
    from app.main import RateLimitMiddleware

    original = settings.request_limit_per_minute
    object.__setattr__(settings, "request_limit_per_minute", 1)
    try:
        bare_app = FastAPI()

        @bare_app.get("/health")
        def health():
            return {"status": "ok"}

        limited_app = RateLimitMiddleware(bare_app)
        assert _get("/health", asgi_app=limited_app).status_code == 200
        limited = _get("/health", asgi_app=limited_app)
        assert limited.status_code == 429
        assert "retry-after" in limited.headers
    finally:
        object.__setattr__(settings, "request_limit_per_minute", original)


def test_production_requires_a_strong_api_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = settings.api_token
    monkeypatch.setattr(main, "PRODUCTION", True)
    object.__setattr__(settings, "api_token", "")
    try:
        with pytest.raises(RuntimeError, match="CODEFORGE_API_TOKEN"):
            main.validate_production_settings()
    finally:
        object.__setattr__(settings, "api_token", original)


def test_production_api_prefix_is_rewritten() -> None:
    response = _get("/api/health", asgi_app=main.ApiPrefixMiddleware(app))
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
