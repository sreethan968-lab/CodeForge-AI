"""Regression tests for EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA."""

import pytest

from app.core.config import Settings, settings
from app.services import ai_provider


@pytest.fixture(autouse=True)
def restore_embedding_settings():
    old = (
        settings.embedding_provider,
        settings.embedding_provider_locked_to_ollama,
        settings.embedding_model,
        settings.embedding_base_url,
        settings.embedding_api_key,
    )
    ai_provider._PROBE_CACHE.clear()
    yield
    object.__setattr__(settings, "embedding_provider", old[0])
    object.__setattr__(settings, "embedding_provider_locked_to_ollama", old[1])
    object.__setattr__(settings, "embedding_model", old[2])
    object.__setattr__(settings, "embedding_base_url", old[3])
    object.__setattr__(settings, "embedding_api_key", old[4])
    ai_provider._PROBE_CACHE.clear()


def test_embedding_lock_defaults_enabled():
    assert Settings().embedding_provider_locked_to_ollama is True


def test_locked_remote_embedding_available_does_not_probe(monkeypatch):
    object.__setattr__(settings, "embedding_provider", "openai")
    object.__setattr__(settings, "embedding_provider_locked_to_ollama", True)
    monkeypatch.setattr(
        ai_provider,
        "probe_http",
        lambda *args, **kwargs: pytest.fail("remote embedding probe"),
    )

    assert ai_provider.embedding_available() is False
    with pytest.raises(ai_provider.AIProviderError, match="LOCKED_TO_OLLAMA"):
        ai_provider.generate_embedding("test")
    with pytest.raises(ai_provider.AIProviderError, match="LOCKED_TO_OLLAMA"):
        ai_provider.generate_embeddings(["test"])


def test_embedding_indexing_guard_rejects_remote_provider_when_locked():
    object.__setattr__(settings, "embedding_provider", "openai")
    object.__setattr__(settings, "embedding_provider_locked_to_ollama", True)

    with pytest.raises(ai_provider.AIProviderError, match="LOCKED_TO_OLLAMA"):
        ai_provider.ensure_embedding_provider_allowed()


def test_locked_ollama_embedding_allowed(monkeypatch):
    object.__setattr__(settings, "embedding_provider", "ollama")
    object.__setattr__(settings, "embedding_provider_locked_to_ollama", True)
    monkeypatch.setattr(ai_provider, "probe_http", lambda *args, **kwargs: True)
    monkeypatch.setattr(
        ai_provider,
        "_post_provider_json",
        lambda client, url, payload: {"embedding": [0.1, 0.2, 0.3]},
    )

    assert ai_provider.embedding_available() is True
    assert ai_provider.generate_embedding("test") == [0.1, 0.2, 0.3]


def test_unlocked_remote_embedding_allowed(monkeypatch):
    object.__setattr__(settings, "embedding_provider", "openai_compatible")
    object.__setattr__(settings, "embedding_provider_locked_to_ollama", False)
    monkeypatch.setattr(ai_provider, "probe_http", lambda *args, **kwargs: True)
    monkeypatch.setattr(
        ai_provider,
        "_post_provider_json",
        lambda client, url, payload: {
            "data": [{"index": 0, "embedding": [0.4, 0.5, 0.6]}]
        },
    )

    assert ai_provider.embedding_available() is True
    assert ai_provider.generate_embedding("test") == [0.4, 0.5, 0.6]