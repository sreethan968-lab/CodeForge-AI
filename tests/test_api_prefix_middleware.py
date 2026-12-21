"""Regression test for the /api and canonical evaluation path compatibility."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from app.main import ApiPrefixMiddleware


async def _echo(request) -> PlainTextResponse:
    return PlainTextResponse(request.url.path)


def _build_app() -> FastAPI:
    app = FastAPI()
    app.router.routes.append(Route("/evaluation/experiments", _echo))
    app.add_middleware(ApiPrefixMiddleware)
    return app


def test_api_prefix_middleware_supports_canonical_and_api_routes() -> None:
    client = TestClient(_build_app())

    canonical = client.get("/evaluation/experiments")
    aliased = client.get("/api/evaluation/experiments")

    assert canonical.status_code == 200
    assert canonical.text == "/evaluation/experiments"
    assert aliased.status_code == 200
    assert aliased.text == "/evaluation/experiments"