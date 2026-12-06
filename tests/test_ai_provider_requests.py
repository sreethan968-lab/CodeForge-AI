"""Provider request failures are returned as explicit AI errors."""

import httpx
import pytest

from types import SimpleNamespace

from app.services import ai_provider
from app.services.ai_provider import AIProviderError, _post_provider_json


@pytest.mark.parametrize(
    ("status_code", "message"),
    [
        (429, "HTTP 429"),
        (500, "HTTP 500"),
    ],
)
def test_provider_http_failures_do_not_escape_as_server_errors(
    status_code: int,
    message: str,
) -> None:
    transport = httpx.MockTransport(
        lambda _: httpx.Response(status_code, json={"error": "upstream failure"})
    )
    with httpx.Client(transport=transport) as client:
        with pytest.raises(AIProviderError, match=message):
            _post_provider_json(client, "https://provider.test/v1/chat", {})


@pytest.mark.parametrize(
    ("put_status", "size", "distance", "should_raise"),
    [
        (200, 768, "Cosine", False),
        (409, 768, "Cosine", False),
        (409, 384, "Cosine", True),
        (409, 768, "Dot", True),
    ],
)
def test_qdrant_collection_vector_configuration_is_verified(
    monkeypatch,
    put_status: int,
    size: int,
    distance: str,
    should_raise: bool,
) -> None:
    class Response:
        def __init__(self, status_code: int, data: dict[str, object]) -> None:
            self.status_code = status_code
            self.data = data

        def raise_for_status(self) -> None:
            if self.status_code >= 400 and self.status_code != 409:
                raise httpx.HTTPStatusError(
                    "request failed",
                    request=httpx.Request("GET", "http://localhost"),
                    response=httpx.Response(self.status_code),
                )

        def json(self) -> dict[str, object]:
            return self.data

    class Client:
        def __enter__(self):
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def put(self, *_: object, **__: object) -> Response:
            return Response(put_status, {})

        def get(self, *_: object, **__: object) -> Response:
            return Response(200, {
                "result": {
                    "config": {
                        "params": {
                            "vectors": {
                                "size": size,
                                "distance": distance,
                            }
                        }
                    }
                }
            })

    monkeypatch.setattr(
        ai_provider,
        "settings",
        SimpleNamespace(
            qdrant_url="http://127.0.0.1:6333",
            qdrant_collection="codeforge",
            qdrant_api_key="",
        ),
    )
    monkeypatch.setattr(ai_provider, "qdrant_available", lambda: True)
    monkeypatch.setattr(ai_provider.httpx, "Client", lambda **_: Client())

    if should_raise:
        with pytest.raises(RuntimeError, match="incompatible vector settings"):
            ai_provider.ensure_qdrant_collection(768)
    else:
        ai_provider.ensure_qdrant_collection(768)
