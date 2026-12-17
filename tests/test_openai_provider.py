"""OpenAI provider integration tests with mocked Responses API responses."""

from types import SimpleNamespace

import pytest

from app.services import ai_provider
from app.services.ai_provider import AIProviderError, LLMGeneration, openai_configured


class FakeUsage:
    def __init__(self, input_tokens: int, output_tokens: int) -> None:
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens


class FakeResponse:
    def __init__(self, content: str, input_tokens: int, output_tokens: int) -> None:
        self.output_text = content
        self.usage = FakeUsage(input_tokens, output_tokens)


class FakeResponses:
    def __init__(self, sequence: list[object]) -> None:
        self._sequence = list(sequence)
        self.calls = 0
        self.last_kwargs: dict[str, object] = {}

    def create(self, **kwargs: object) -> object:
        self.calls += 1
        self.last_kwargs = kwargs
        item = self._sequence.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeClient:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        self.responses = FakeResponses([])


def _enable_openai(monkeypatch, client: FakeClient) -> None:
    monkeypatch.setattr(
        ai_provider,
        "settings",
        SimpleNamespace(
            llm_provider="openai",
            llm_base_url="http://127.0.0.1:11434",
            llm_api_key="",
            llm_model="",
            openai_enabled=True,
            openai_base_url="https://api.openai.com/v1",
            openai_api_key="sk-test-123",
            openai_model="gpt-5",
            openai_request_timeout_seconds=5.0,
            openai_max_retries=3,
            provider_request_timeout_seconds=5.0,
            llm_max_context_chars=12000,
        ),
    )
    monkeypatch.setattr(ai_provider, "_openai_client", lambda: client)


def test_openai_not_configured_when_disabled(monkeypatch):
    monkeypatch.setattr(
        ai_provider,
        "settings",
        SimpleNamespace(
            openai_enabled=False, openai_api_key="", openai_model=""
        ),
    )
    assert openai_configured() is False


def test_openai_configured_requires_all_three(monkeypatch):
    base = dict(
        openai_enabled=True, openai_api_key="sk-test", openai_model="gpt-5"
    )
    monkeypatch.setattr(
        ai_provider, "settings", SimpleNamespace(**base)
    )
    assert openai_configured() is True

    monkeypatch.setattr(
        ai_provider,
        "settings",
        SimpleNamespace(**{**base, "openai_enabled": False}),
    )
    assert openai_configured() is False

    monkeypatch.setattr(
        ai_provider,
        "settings",
        SimpleNamespace(**{**base, "openai_api_key": ""}),
    )
    assert openai_configured() is False

    monkeypatch.setattr(
        ai_provider,
        "settings",
        SimpleNamespace(**{**base, "openai_model": ""}),
    )
    assert openai_configured() is False


def test_openai_generate_answer_returns_measured_usage(monkeypatch):
    client = FakeClient()
    client.responses = FakeResponses([
        FakeResponse("The function is defined at [src/example.py:3].", 10, 7)
    ])
    _enable_openai(monkeypatch, client)

    result = ai_provider.generate_answer(
        "Where is foo defined?", [("src/example.py", 3, "def foo():\n    pass")]
    )

    assert isinstance(result, LLMGeneration)
    assert result.content == "The function is defined at [src/example.py:3]."
    assert result.provider == "openai"
    assert result.model == "gpt-5"
    assert result.input_tokens == 10
    assert result.output_tokens == 7
    assert result.total_tokens == 17
    assert result.latency_ms >= 0
    assert client.responses.calls == 1
    assert client.responses.last_kwargs.get("model") == "gpt-5"


def test_openai_bounded_retries_on_transient_failure(monkeypatch):
    failure = AIProviderError("rate limited")
    client = FakeClient()
    client.responses = FakeResponses([
        failure,
        failure,
        FakeResponse("Recovered after retries.", 4, 2),
    ])
    _enable_openai(monkeypatch, client)

    result = ai_provider.generate_answer("q", [])

    assert result.content == "Recovered after retries."
    assert result.total_tokens == 6
    assert client.responses.calls == 3


def test_openai_exhausts_retries_then_raises(monkeypatch):
    client = FakeClient()
    client.responses = FakeResponses([
        AIProviderError("still failing"),
        AIProviderError("still failing"),
        AIProviderError("still failing"),
    ])
    _enable_openai(monkeypatch, client)

    with pytest.raises(AIProviderError, match="after 3 attempt"):
        ai_provider.generate_answer("q", [])

    assert client.responses.calls == 3


def test_openai_not_enabled_raises_without_live_call(monkeypatch):
    monkeypatch.setattr(
        ai_provider,
        "settings",
        SimpleNamespace(
            llm_provider="openai",
            llm_base_url="http://127.0.0.1:11434",
            llm_api_key="",
            llm_model="",
            openai_enabled=False,
            openai_api_key="",
            openai_model="",
        ),
    )
    calls = {"client": 0}
    monkeypatch.setattr(
        ai_provider,
        "_openai_client",
        lambda: (calls.__setitem__("client", calls["client"] + 1), FakeClient())[1],
    )

    with pytest.raises(AIProviderError, match="not enabled"):
        ai_provider.generate_answer("q", [])

    assert calls["client"] == 0


def test_application_works_without_openai_key(monkeypatch):
    # With OPENAI_ENABLED=false (the default), the OpenAI provider is
    # unavailable but the application itself is functional.
    monkeypatch.setattr(
        ai_provider,
        "settings",
        SimpleNamespace(
            llm_provider="ollama",
            openai_enabled=False,
            openai_api_key="",
            openai_model="",
        ),
    )
    assert openai_configured() is False
