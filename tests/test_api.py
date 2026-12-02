"""Endpoint tests using HTTPX against the ASGI app. No live server."""

import asyncio

from httpx import ASGITransport, AsyncClient

from app.main import app


def _get(path: str):
    async def request():
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get(path)

    return asyncio.run(request())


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
