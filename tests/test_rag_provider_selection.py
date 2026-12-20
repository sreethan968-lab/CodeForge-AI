"""Regression tests for explicit provider selection in adaptive RAG."""

from pathlib import Path

import pytest

from app.agents import rag_graph
from app.models.ai import Citation
from app.models.repository_file import RepositoryFile
from app.services import ai_provider
from app.services.ai_provider import (
    LLMGeneration,
    ProviderSelectionError,
    ProviderUnavailableError,
    available_llm_providers,
)
from app.services.claim_verification import (
    ClaimVerificationReport,
    VerificationResult,
)


def _file() -> RepositoryFile:
    return RepositoryFile(
        repository_id="r" * 32,
        path="src/example.py",
        name="example.py",
        extension=".py",
        language="Python",
        size_bytes=100,
        object_id="a" * 40,
        is_binary=False,
        is_readable=True,
    )


def _citation() -> Citation:
    return Citation(
        repository_id="r" * 32,
        path="src/example.py",
        object_id="a" * 40,
        language="Python",
        start_line=1,
        end_line=1,
        snippet="def foo():\n    pass",
    )


def _report() -> ClaimVerificationReport:
    return ClaimVerificationReport(repository_id="r" * 32, results=[])


def _generation(provider: str) -> LLMGeneration:
    return LLMGeneration(
        content="The function foo is defined in src/example.py.",
        input_tokens=0,
        output_tokens=0,
        total_tokens=0,
        provider=provider,
        model="test-model",
        latency_ms=1.0,
    )


@pytest.fixture(autouse=True)
def restore_default_provider():
    old = ai_provider.settings.llm_provider
    yield
    object.__setattr__(ai_provider.settings, "llm_provider", old)


def _install(monkeypatch, available_provider: str | None, generate_provider: str | None = None):
    calls = {"retrieve": 0, "generate": 0, "verify": 0}

    def fake_retrieve(*args, **kwargs):
        calls["retrieve"] += 1
        return "hybrid", [_citation()]

    def fake_generate(question, context, **kwargs):
        calls["generate"] += 1
        provider = kwargs.get("provider") or generate_provider or "ollama"
        return _generation(provider)

    def fake_verify(*args, **kwargs):
        calls["verify"] += 1
        return _report()

    monkeypatch.setattr(rag_graph, "retrieve_hybrid", fake_retrieve)
    monkeypatch.setattr(rag_graph, "search_repository", lambda *a, **k: [])
    monkeypatch.setattr(rag_graph, "generate_answer", fake_generate)
    monkeypatch.setattr(rag_graph, "verify_answer", fake_verify)
    monkeypatch.setattr(
        rag_graph,
        "llm_provider_available",
        lambda provider: provider == available_provider,
    )
    monkeypatch.setattr(
        rag_graph,
        "llm_available",
        lambda provider=None: provider is None or provider == available_provider,
    )
    return calls


def test_explicit_ollama_used_when_openai_disabled(monkeypatch):
    object.__setattr__(ai_provider.settings, "llm_provider", "openai")
    calls = _install(monkeypatch, "ollama")

    response = rag_graph.run_rag_graph(
        "r" * 32, Path("."), [_file()], "Where is foo?", provider="ollama"
    )

    assert calls["generate"] == 1
    assert response.provider == "ollama"
    assert "foo" in response.answer


def test_explicit_openai_used_when_ollama_unavailable(monkeypatch):
    object.__setattr__(ai_provider.settings, "llm_provider", "ollama")
    calls = _install(monkeypatch, "openai")

    response = rag_graph.run_rag_graph(
        "r" * 32, Path("."), [_file()], "Where is foo?", provider="openai"
    )

    assert calls["generate"] == 1
    assert response.provider == "openai"
    assert "foo" in response.answer


@pytest.mark.parametrize("provider", ["ollama", "openai"])
def test_default_none_with_explicit_override(monkeypatch, provider):
    object.__setattr__(ai_provider.settings, "llm_provider", "none")
    calls = _install(monkeypatch, provider)

    response = rag_graph.run_rag_graph(
        "r" * 32, Path("."), [_file()], "Where is foo?", provider=provider
    )

    assert calls["generate"] == 1
    assert response.provider == provider


@pytest.mark.parametrize("provider", ["ollama", "openai"])
def test_both_providers_unavailable_raises_without_fallback(monkeypatch, provider):
    calls = _install(monkeypatch, None)
    monkeypatch.setattr(
        rag_graph, "generate_answer", lambda *a, **k: pytest.fail("provider fallback")
    )

    with pytest.raises(ProviderUnavailableError, match="Refusing to fall back"):
        rag_graph.run_rag_graph(
            "r" * 32, Path("."), [_file()], "Where is foo?", provider=provider
        )

    assert calls["retrieve"] == 0
    assert calls["generate"] == 0


def test_invalid_provider_raises_without_calling_provider(monkeypatch):
    calls = _install(monkeypatch, "ollama")
    monkeypatch.setattr(
        rag_graph, "generate_answer", lambda *a, **k: pytest.fail("invalid provider")
    )

    with pytest.raises(ProviderSelectionError, match="Invalid LLM provider"):
        rag_graph.run_rag_graph(
            "r" * 32, Path("."), [_file()], "Where is foo?", provider="bogus"
        )

    assert calls["retrieve"] == 0
    assert calls["generate"] == 0


def test_provider_comparison_with_partial_availability(monkeypatch):
    monkeypatch.setattr(
        ai_provider,
        "llm_provider_available",
        lambda provider: provider == "ollama",
    )
    assert available_llm_providers() == ["ollama"]

    monkeypatch.setattr(
        ai_provider,
        "llm_provider_available",
        lambda provider: provider == "openai",
    )
    assert available_llm_providers() == ["openai"]

    monkeypatch.setattr(ai_provider, "llm_provider_available", lambda provider: False)
    assert available_llm_providers() == []