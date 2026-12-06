"""Provider URL security checks."""

import pytest

from app.services.ai_provider import safe_service_origin, validate_service_url


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:11434",
        "http://localhost:6333",
        "https://api.example.com",
    ],
)
def test_allowed_provider_urls(url: str) -> None:
    assert validate_service_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "http://api.example.com",
        "http://192.168.1.20:11434",
        "ftp://localhost:11434",
        "http://user:secret@localhost:11434",
    ],
)
def test_rejects_unsafe_provider_urls(url: str) -> None:
    with pytest.raises(ValueError):
        validate_service_url(url)


def test_remote_https_url_without_trailing_slash_is_normalized() -> None:
    assert validate_service_url("https://api.example.com/") == "https://api.example.com"


def test_safe_service_origin_never_returns_url_credentials_or_path() -> None:
    assert safe_service_origin(
        "https://user:secret@example.com:8443/private?token=hidden"
    ) == "https://example.com:8443"
