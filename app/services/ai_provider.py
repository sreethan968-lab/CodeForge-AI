"""Configurable LLM, embedding, and Qdrant HTTP provider clients."""

from math import sqrt
from ipaddress import ip_address
from typing import Sequence
from urllib.parse import urlsplit

import httpx

from app.core.config import settings


class AIProviderError(RuntimeError):
    """A configured AI provider failed to complete a request."""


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


def llm_available() -> bool:
    if settings.llm_provider == "ollama":
        return probe_http(f"{settings.llm_base_url}/api/tags")
    if settings.llm_provider in {"openai", "openai_compatible"}:
        return bool(
            settings.llm_model
            and probe_http(
                f"{settings.llm_base_url}/v1/models",
                provider_headers(settings.llm_api_key),
            )
        )
    return False


def embedding_available() -> bool:
    if settings.embedding_provider == "ollama":
        return probe_http(f"{settings.embedding_base_url}/api/tags")
    if settings.embedding_provider in {"openai", "openai_compatible"}:
        return bool(
            settings.embedding_model
            and probe_http(
                f"{settings.embedding_base_url}/v1/models",
                provider_headers(settings.embedding_api_key),
            )
        )
    return False


def qdrant_available() -> bool:
    if not settings.qdrant_url:
        return False
    return probe_http(
        f"{settings.qdrant_url}/collections",
        provider_headers(settings.qdrant_api_key),
        timeout_seconds=0.75,
    )


def generate_embedding(text: str) -> list[float]:
    provider = settings.embedding_provider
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


def generate_answer(
    question: str,
    context: Sequence[tuple[str, int, str]],
) -> str:
    provider = settings.llm_provider
    if provider not in {"ollama", "openai", "openai_compatible"}:
        raise RuntimeError("No LLM provider is configured.")
    if not llm_available():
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

    if provider == "ollama":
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
                            "content": (
                                "You are a repository-grounded software engineering assistant. "
                                "The supplied source evidence is the complete source of truth. "
                                "Do not use prior knowledge to invent APIs, inputs, or behavior. "
                                "If evidence is insufficient, say so. Cite every concrete claim "
                                "with a supplied [path:line] reference."
                            ),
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
            return content.strip()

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
                        "content": (
                            "You are a repository-grounded software engineering assistant. "
                            "The supplied source evidence is the complete source of truth. "
                            "Do not use prior knowledge to invent APIs, inputs, or behavior. "
                            "If evidence is insufficient, say so. Cite every concrete claim "
                            "with a supplied [path:line] reference."
                        ),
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
        return content.strip()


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
