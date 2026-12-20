"""Configurable LLM, embedding, and Qdrant HTTP provider clients."""

from __future__ import annotations

from dataclasses import dataclass
from ipaddress import ip_address
from math import sqrt
import time
from time import perf_counter, sleep
from typing import Sequence
from urllib.parse import urlsplit

import httpx

from app.core.config import settings


class AIProviderError(RuntimeError):
    """A configured AI provider failed to complete a request."""


LLM_PROVIDERS = frozenset({"ollama", "openai", "openai_compatible"})


class ProviderSelectionError(ValueError):
    """The requested LLM provider is not a supported explicit selection."""


class ProviderUnavailableError(RuntimeError):
    """An explicitly selected LLM provider is unavailable or unconfigured."""


@dataclass
class LLMGeneration:
    """A generated answer with genuinely measured usage and latency."""

    content: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    provider: str
    model: str
    latency_ms: float


def _post_provider_json(
    client: httpx.Client,
    url: str,
    payload: dict[str, object],
) -> dict[str, object]:
    try:
        response = client.post(url, json=payload)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise AIProviderError(
            f"Configured AI provider returned HTTP {exc.response.status_code}."
        ) from exc
    except httpx.RequestError as exc:
        raise AIProviderError("Unable to reach the configured AI provider.") from exc
    try:
        data = response.json()
    except ValueError as exc:
        raise AIProviderError("Configured AI provider returned invalid JSON.") from exc
    if not isinstance(data, dict):
        raise AIProviderError("Configured AI provider returned an invalid response.")
    return data


def validate_service_url(url: str) -> str:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Provider URLs must use HTTP or HTTPS and include a host.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Provider URLs must not embed credentials.")

    host = parsed.hostname.lower()
    is_loopback = host == "localhost"
    if not is_loopback:
        try:
            is_loopback = ip_address(host).is_loopback
        except ValueError:
            is_loopback = False
    if parsed.scheme == "http" and not is_loopback:
        raise ValueError("Remote provider URLs must use HTTPS.")
    return url.rstrip("/")


def safe_service_origin(url: str) -> str:
    try:
        parsed = urlsplit(url)
    except ValueError:
        return "invalid URL configuration"
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return "invalid URL configuration"
    try:
        port_value = parsed.port
    except ValueError:
        return "invalid URL configuration"
    host = parsed.hostname
    try:
        if ip_address(host).version == 6:
            host = f"[{host}]"
    except ValueError:
        pass
    port = f":{port_value}" if port_value is not None else ""
    return f"{parsed.scheme}://{host}{port}"


def provider_headers(api_key: str) -> dict[str, str]:
    if not api_key:
        return {}
    return {"Authorization": f"Bearer {api_key}"}


def limit_context(
    context: Sequence[tuple[str, int, str]],
) -> list[tuple[str, int, str]]:
    remaining = max(0, settings.llm_max_context_chars)
    limited: list[tuple[str, int, str]] = []
    for path, line, snippet in context:
        prefix = f"[{path}:{line}]\n"
        allowance = remaining - len(prefix) - 2
        if allowance <= 0:
            break
        clipped = snippet[:allowance]
        limited.append((path, line, clipped))
        remaining -= len(prefix) + len(clipped) + 2
        if len(clipped) < len(snippet):
            break
    return limited


def context_char_count(context: Sequence[tuple[str, int, str]]) -> int:
    return sum(len(f"[{path}:{line}]\n{snippet}\n\n") for path, line, snippet in context)


def probe_http(
    url: str,
    headers: dict[str, str] | None = None,
    timeout_seconds: float = 3.0,
) -> bool:
    try:
        validate_service_url(url)
        with httpx.Client(
            timeout=httpx.Timeout(timeout_seconds),
            headers=headers or {},
        ) as client:
            return 200 <= client.get(url).status_code < 300
    except (httpx.HTTPError, OSError, ValueError):
        return False


def resolve_llm_provider(provider: str | None) -> str:
    """Return the effective provider or reject an invalid explicit selection."""

    if provider is None:
        effective = settings.llm_provider.strip().lower()
        if effective == "none":
            return "none"
        if effective not in LLM_PROVIDERS:
            raise ProviderSelectionError(
                f"Invalid default LLM provider {settings.llm_provider!r}. "
                f"Choose one of: {', '.join(sorted(LLM_PROVIDERS))}, or none."
            )
        return effective

    effective = provider.strip().lower()
    if effective not in LLM_PROVIDERS:
        raise ProviderSelectionError(
            f"Invalid LLM provider {provider!r}. "
            f"Choose one of: {', '.join(sorted(LLM_PROVIDERS))}."
        )
    return effective


def llm_provider_available(provider: str | None) -> bool:
    effective = resolve_llm_provider(provider)
    if effective == "none":
        return False
    return _provider_available(effective)


def available_llm_providers() -> list[str]:
    """Return providers that are configured/available, in preference order."""

    return [
        provider
        for provider in ("ollama", "openai", "openai_compatible")
        if llm_provider_available(provider)
    ]


def llm_available(provider: str | None = None) -> bool:
    return llm_provider_available(provider)


def _provider_available(provider: str) -> bool:
    if provider == "ollama":
        return probe_http(f"{settings.llm_base_url}/api/tags")
    if provider == "openai":
        # OpenAI availability is determined by explicit configuration only; no
        # live request is made, so no paid call is issued without approval.
        return openai_configured()
    if provider == "openai_compatible":
        return bool(
            settings.llm_model
            and probe_http(
                f"{settings.llm_base_url}/v1/models",
                provider_headers(settings.llm_api_key),
            )
        )
    return False


_PROBE_CACHE: dict[str, tuple[float, bool]] = {}
_PROBE_TTL_SECONDS = 15.0


def _cached_probe(key: str, probe, ttl: float = _PROBE_TTL_SECONDS) -> bool:
    now = time.monotonic()
    cached = _PROBE_CACHE.get(key)
    if cached is not None and now - cached[0] < ttl:
        return cached[1]
    value = probe()
    _PROBE_CACHE[key] = (now, value)
    return value


def ensure_embedding_provider_allowed() -> str:
    """Enforce the local-embedding lock before any embedding HTTP request."""

    provider = settings.embedding_provider
    if settings.embedding_provider_locked_to_ollama and provider != "ollama":
        raise AIProviderError(
            "EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA=true restricts embeddings to "
            f"the local Ollama provider; refusing remote embedding provider {provider!r}."
        )
    return provider


def embedding_available() -> bool:
    if settings.embedding_provider_locked_to_ollama and settings.embedding_provider != "ollama":
        return False
    if settings.embedding_provider == "ollama":
        return _cached_probe(
            "embedding_ollama",
            lambda: probe_http(f"{settings.embedding_base_url}/api/tags"),
        )
    if settings.embedding_provider in {"openai", "openai_compatible"}:
        def probe() -> bool:
            return bool(
                settings.embedding_model
                and probe_http(
                    f"{settings.embedding_base_url}/v1/models",
                    provider_headers(settings.embedding_api_key),
                )
            )
        return _cached_probe("embedding_openai", probe)
    return False


def qdrant_available() -> bool:
    if not settings.qdrant_url:
        return False
    return _cached_probe(
        "qdrant",
        lambda: probe_http(
            f"{settings.qdrant_url}/collections",
            provider_headers(settings.qdrant_api_key),
            timeout_seconds=0.75,
        ),
    )


def openai_configured() -> bool:
    """OpenAI is only usable when explicitly enabled, keyed, and modelled.

    No live network call is made here so no paid request is issued without
    explicit authorization.
    """
    return bool(
        settings.openai_enabled
        and settings.openai_api_key
        and settings.openai_model
    )


def _openai_client():
    """Lazily construct the official OpenAI SDK client (server-side only)."""
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise AIProviderError(
            "The openai Python SDK is not installed. Install it to use the "
            "OpenAI provider, or keep LLM_PROVIDER=ollama."
        ) from exc
    return OpenAI(
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        timeout=settings.openai_request_timeout_seconds,
    )


def _run_openai_with_retries(fn, max_retries: int, timeout_seconds: float):
    """Run an OpenAI SDK call with bounded retries for transient failures."""
    last_error: Exception | None = None
    for attempt in range(1, int(max_retries) + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - surface provider errors
            last_error = exc
            if attempt >= int(max_retries):
                break
            sleep(min(2.0 * attempt, 10.0))
    raise AIProviderError(
        f"OpenAI provider failed after {int(max_retries)} attempt(s): {last_error}"
    ) from last_error


def generate_embedding(text: str) -> list[float]:
    provider = settings.embedding_provider
    ensure_embedding_provider_allowed()
    headers = provider_headers(settings.embedding_api_key)
    timeout_seconds = min(
        60.0,
        max(1.0, settings.embedding_request_timeout_seconds),
    )

    if provider == "ollama":
        validate_service_url(settings.embedding_base_url)
        with httpx.Client(timeout=httpx.Timeout(timeout_seconds), headers=headers) as client:
            data = _post_provider_json(
                client,
                f"{settings.embedding_base_url}/api/embed",
                {"model": settings.embedding_model, "input": text},
            )
            embeddings = data.get("embeddings")
            vector = (
                embeddings[0]
                if isinstance(embeddings, list) and embeddings
                else data.get("embedding")
            )
    elif provider in {"openai", "openai_compatible"}:
        validate_service_url(settings.embedding_base_url)
        with httpx.Client(timeout=httpx.Timeout(timeout_seconds), headers=headers) as client:
            data = _post_provider_json(
                client,
                f"{settings.embedding_base_url}/v1/embeddings",
                {"model": settings.embedding_model, "input": text},
            )
            items = data.get("data")
            vector = (
                items[0].get("embedding")
                if isinstance(items, list)
                and items
                and isinstance(items[0], dict)
                else None
            )
    else:
        raise RuntimeError("No embedding provider is configured.")

    if not isinstance(vector, list) or not vector:
        raise RuntimeError("Embedding provider returned an empty vector.")
    if not all(isinstance(value, (int, float)) for value in vector):
        raise RuntimeError("Embedding provider returned invalid vector values.")
    return [float(value) for value in vector]


def _validate_embedding_vectors(raw: list[object], expected_count: int) -> list[list[float]]:
    if not isinstance(raw, list) or len(raw) != expected_count:
        raise AIProviderError("Embedding provider returned an unexpected number of vectors.")
    vectors: list[list[float]] = []
    dimension: int | None = None
    for item in raw:
        if not isinstance(item, list) or not item:
            raise AIProviderError("Embedding provider returned an invalid vector.")
        if dimension is None:
            dimension = len(item)
        elif len(item) != dimension:
            raise AIProviderError("Embedding provider returned inconsistent vector dimensions.")
        vector: list[float] = []
        for value in item:
            if (
                not isinstance(value, (int, float))
                or value != value
                or abs(value) == float("inf")
            ):
                raise AIProviderError("Embedding provider returned a non-finite value.")
            vector.append(float(value))
        vectors.append(vector)
    return vectors


def generate_embeddings(texts: Sequence[str]) -> list[list[float]]:
    values = list(texts)
    if not values:
        return []
    provider = settings.embedding_provider
    ensure_embedding_provider_allowed()
    if provider == "ollama":
        validate_service_url(settings.embedding_base_url)
        with httpx.Client(timeout=httpx.Timeout(120.0)) as client:
            data = _post_provider_json(
                client,
                f"{settings.embedding_base_url}/api/embed",
                {"model": settings.embedding_model, "input": values},
            )
        embeddings = data.get("embeddings")
        if (
            isinstance(embeddings, list)
            and len(embeddings) == len(values)
            and all(isinstance(item, list) and item for item in embeddings)
        ):
            return _validate_embedding_vectors(embeddings, len(values))
        return [generate_embedding(text) for text in values]
    if provider in {"openai", "openai_compatible"}:
        validate_service_url(settings.embedding_base_url)
        with httpx.Client(timeout=httpx.Timeout(120.0)) as client:
            data = _post_provider_json(
                client,
                f"{settings.embedding_base_url}/v1/embeddings",
                {"model": settings.embedding_model, "input": values},
            )
        items = data.get("data")
        if isinstance(items, list) and len(items) == len(values):
            def order(item: object) -> int:
                if isinstance(item, dict):
                    index = item.get("index")
                    return index if isinstance(index, int) else 0
                return 0

            ordered = sorted(items, key=order)
            vectors = [
                item.get("embedding")
                if isinstance(item, dict)
                else None
                for item in ordered
            ]
            if all(isinstance(item, list) and item for item in vectors):
                return _validate_embedding_vectors(vectors, len(values))
        return [generate_embedding(text) for text in values]
    raise RuntimeError("No embedding provider is configured.")


def generate_answer(
    question: str,
    context: Sequence[tuple[str, int, str]],
    provider: str | None = None,
) -> LLMGeneration:
    effective_provider = provider or settings.llm_provider
    if effective_provider not in {"ollama", "openai", "openai_compatible"}:
        raise RuntimeError("No LLM provider is configured.")
    if effective_provider == "openai" and not openai_configured():
        raise AIProviderError(
            "The OpenAI provider is not enabled. Set OPENAI_ENABLED=true, "
            "OPENAI_API_KEY, and OPENAI_MODEL to authorize cloud inference."
        )
    if not _provider_available(effective_provider):
        raise RuntimeError("The configured LLM provider is unavailable.")
    validate_service_url(settings.llm_base_url)
    timeout_seconds = min(
        60.0,
        max(1.0, settings.provider_request_timeout_seconds),
    )

    bounded_context = limit_context(context)
    context_text = "\n\n".join(
        f"[{path}:{line}]\n{snippet}"
        for path, line, snippet in bounded_context
    )
    prompt = (
        "Answer using only the cited source evidence. "
        "If the evidence is insufficient, say so. Never invent symbols or behavior. "
        "Reference evidence using [path:line] citations.\n\n"
        f"Evidence:\n{context_text}\n\nQuestion:\n{question}"
    )
    system_prompt = (
        "You are a repository-grounded software engineering assistant. "
        "The supplied source evidence is the complete source of truth. "
        "Do not use prior knowledge to invent APIs, inputs, or behavior. "
        "If evidence is insufficient, say so. Cite every concrete claim "
        "with a supplied [path:line] reference."
    )
    started_at = perf_counter()

    if effective_provider == "ollama":
        with httpx.Client(
            timeout=httpx.Timeout(timeout_seconds),
            headers=provider_headers(settings.llm_api_key),
        ) as client:
            data = _post_provider_json(
                client,
                f"{settings.llm_base_url}/api/chat",
                {
                    "model": settings.llm_model,
                    "stream": False,
                    "messages": [
                        {
                            "role": "system",
                            "content": system_prompt,
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "options": {
                        "temperature": settings.llm_temperature,
                        "num_ctx": settings.llm_num_ctx,
                        "num_predict": settings.llm_num_predict,
                    },
                },
            )
        message = data.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            raise AIProviderError("Configured LLM returned no message content.")
        latency_ms = round((perf_counter() - started_at) * 1000, 3)
        # Ollama does not return reliable token usage; report zero rather than
        # fabricate numbers.
        return LLMGeneration(
            content=content.strip(),
            input_tokens=0,
            output_tokens=0,
            total_tokens=0,
            provider="ollama",
            model=settings.llm_model,
            latency_ms=latency_ms,
        )

    if effective_provider == "openai":
        if not openai_configured():
            raise AIProviderError(
                "The OpenAI provider is not enabled. Set OPENAI_ENABLED=true, "
                "OPENAI_API_KEY, and OPENAI_MODEL to authorize cloud inference."
            )

        def _call() -> object:
            client = _openai_client()
            return client.responses.create(
                model=settings.openai_model,
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
            )

        response = _run_openai_with_retries(
            _call,
            settings.openai_max_retries,
            timeout_seconds,
        )
        content = getattr(response, "output_text", None) or ""
        if not isinstance(content, str) or not content.strip():
            raise AIProviderError("OpenAI provider returned no message content.")
        usage = getattr(response, "usage", None) or {}
        input_tokens = int(
            getattr(usage, "input_tokens", usage.get("input_tokens", 0) if isinstance(usage, dict) else 0)
            or 0
        )
        output_tokens = int(
            getattr(usage, "output_tokens", usage.get("output_tokens", 0) if isinstance(usage, dict) else 0)
            or 0
        )
        latency_ms = round((perf_counter() - started_at) * 1000, 3)
        return LLMGeneration(
            content=content.strip(),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            provider="openai",
            model=settings.openai_model,
            latency_ms=latency_ms,
        )

    # openai_compatible preserves the existing HTTP behavior.
    with httpx.Client(
        timeout=httpx.Timeout(timeout_seconds),
        headers=provider_headers(settings.llm_api_key),
    ) as client:
        data = _post_provider_json(
            client,
            f"{settings.llm_base_url}/v1/chat/completions",
            {
                "model": settings.llm_model,
                "temperature": settings.llm_temperature,
                "max_tokens": settings.llm_num_predict,
                "messages": [
                    {
                        "role": "system",
                        "content": system_prompt,
                    },
                    {"role": "user", "content": prompt},
                ],
            },
        )
        choices = data.get("choices")
        message = (
            choices[0].get("message")
            if isinstance(choices, list)
            and choices
            and isinstance(choices[0], dict)
            else None
        )
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            raise AIProviderError("Configured LLM returned no message content.")
        latency_ms = round((perf_counter() - started_at) * 1000, 3)
        usage = data.get("usage") or {}
        input_tokens = int(usage.get("prompt_tokens", 0) or 0)
        output_tokens = int(usage.get("completion_tokens", 0) or 0)
        return LLMGeneration(
            content=content.strip(),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            provider="openai_compatible",
            model=settings.llm_model,
            latency_ms=latency_ms,
        )


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


def ensure_qdrant_collection(dimensions: int) -> None:
    validate_service_url(settings.qdrant_url)
    if not qdrant_available():
        raise RuntimeError("Qdrant is unavailable.")
    headers = provider_headers(settings.qdrant_api_key)
    with httpx.Client(timeout=httpx.Timeout(30.0), headers=headers) as client:
        response = client.put(
            f"{settings.qdrant_url}/collections/{settings.qdrant_collection}",
            json={"vectors": {"size": dimensions, "distance": "Cosine"}},
        )
        if response.status_code != 409:
            response.raise_for_status()

        response = client.get(
            f"{settings.qdrant_url}/collections/{settings.qdrant_collection}"
        )
        response.raise_for_status()
        collection = response.json().get("result", {})
        vectors = (
            collection.get("config", {})
            .get("params", {})
            .get("vectors", {})
        )
        if (
            not isinstance(vectors, dict)
            or vectors.get("size") != dimensions
            or vectors.get("distance") != "Cosine"
        ):
            raise RuntimeError(
                "The existing Qdrant collection has incompatible vector settings."
            )


def upsert_qdrant_point(
    point_id: str,
    vector: list[float],
    payload: dict[str, object],
) -> None:
    validate_service_url(settings.qdrant_url)
    with httpx.Client(
        timeout=httpx.Timeout(30.0),
        headers=provider_headers(settings.qdrant_api_key),
    ) as client:
        response = client.put(
            f"{settings.qdrant_url}/collections/{settings.qdrant_collection}/points",
            json={"points": [{"id": point_id, "vector": vector, "payload": payload}]},
        )
        response.raise_for_status()


def search_qdrant(
    vector: list[float],
    limit: int,
    repository_id: str,
    provider: str,
    model: str,
) -> list[dict[str, object]]:
    validate_service_url(settings.qdrant_url)
    if not qdrant_available():
        return []
    with httpx.Client(
        timeout=httpx.Timeout(30.0),
        headers=provider_headers(settings.qdrant_api_key),
    ) as client:
        response = client.post(
            f"{settings.qdrant_url}/collections/{settings.qdrant_collection}/points/search",
            json={
                "vector": vector,
                "limit": limit,
                "with_payload": True,
                "filter": {
                    "must": [
                        {
                            "key": "repository_id",
                            "match": {"value": repository_id},
                        },
                        {"key": "provider", "match": {"value": provider}},
                        {"key": "model", "match": {"value": model}},
                    ]
                },
            },
        )
        if response.status_code == 404:
            return []
        response.raise_for_status()
        return response.json().get("result", [])


def delete_qdrant_paths(repository_id: str, paths: list[str]) -> None:
    if not paths or not qdrant_available():
        return
    with httpx.Client(
        timeout=httpx.Timeout(30.0),
        headers=provider_headers(settings.qdrant_api_key),
    ) as client:
        response = client.post(
            f"{settings.qdrant_url}/collections/{settings.qdrant_collection}/points/delete",
            params={"wait": "true"},
            json={
                "filter": {
                    "must": [
                        {
                            "key": "repository_id",
                            "match": {"value": repository_id},
                        },
                        {
                            "key": "path",
                            "match": {"any": paths},
                        },
                    ]
                }
            },
        )
        if response.status_code != 404:
            response.raise_for_status()
