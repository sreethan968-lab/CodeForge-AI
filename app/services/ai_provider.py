"""Configurable LLM, embedding, and Qdrant HTTP provider clients."""

from math import sqrt
from typing import Sequence

import httpx

from app.core.config import settings


def provider_headers(api_key: str) -> dict[str, str]:
    if not api_key:
        return {}
    return {"Authorization": f"Bearer {api_key}"}


def probe_http(url: str, headers: dict[str, str] | None = None) -> bool:
    try:
        with httpx.Client(timeout=httpx.Timeout(3.0), headers=headers or {}) as client:
            return client.get(url).status_code < 500
    except (httpx.HTTPError, OSError):
        return False


def llm_available() -> bool:
    if settings.llm_provider == "ollama":
        return probe_http(f"{settings.llm_base_url}/api/tags")
    if settings.llm_provider in {"openai", "openai_compatible"}:
        return bool(settings.llm_model and settings.llm_base_url)
    return False


def embedding_available() -> bool:
    if settings.embedding_provider == "ollama":
        return probe_http(f"{settings.embedding_base_url}/api/tags")
    if settings.embedding_provider in {"openai", "openai_compatible"}:
        return bool(settings.embedding_model and settings.embedding_base_url)
    return False


def qdrant_available() -> bool:
    if not settings.qdrant_url:
        return False
    return probe_http(
        f"{settings.qdrant_url}/collections",
        provider_headers(settings.qdrant_api_key),
    )


def generate_embedding(text: str) -> list[float]:
    provider = settings.embedding_provider
    headers = provider_headers(settings.embedding_api_key)

    if provider == "ollama":
        with httpx.Client(timeout=httpx.Timeout(60.0), headers=headers) as client:
            response = client.post(
                f"{settings.embedding_base_url}/api/embed",
                json={"model": settings.embedding_model, "input": text},
            )
            response.raise_for_status()
            data = response.json()
            vector = data.get("embeddings", [None])[0] or data.get("embedding")
    elif provider in {"openai", "openai_compatible"}:
        with httpx.Client(timeout=httpx.Timeout(60.0), headers=headers) as client:
            response = client.post(
                f"{settings.embedding_base_url}/v1/embeddings",
                json={"model": settings.embedding_model, "input": text},
            )
            response.raise_for_status()
            vector = response.json()["data"][0]["embedding"]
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

    context_text = "\n\n".join(
        f"[{path}:{line}]\n{snippet}"
        for path, line, snippet in context
    )
    prompt = (
        "Answer using only the cited source evidence. "
        "If the evidence is insufficient, say so. Never invent symbols or behavior. "
        "Reference evidence using [path:line] citations.\n\n"
        f"Evidence:\n{context_text}\n\nQuestion:\n{question}"
    )

    if provider == "ollama":
        with httpx.Client(
            timeout=httpx.Timeout(120.0),
            headers=provider_headers(settings.llm_api_key),
        ) as client:
            response = client.post(
                f"{settings.llm_base_url}/api/chat",
                json={
                    "model": settings.llm_model,
                    "stream": False,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are a repository-grounded software engineering assistant.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "options": {"temperature": 0.1},
                },
            )
            response.raise_for_status()
            return response.json()["message"]["content"].strip()

    with httpx.Client(
        timeout=httpx.Timeout(120.0),
        headers=provider_headers(settings.llm_api_key),
    ) as client:
        response = client.post(
            f"{settings.llm_base_url}/v1/chat/completions",
            json={
                "model": settings.llm_model,
                "temperature": 0.1,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a repository-grounded software engineering assistant.",
                    },
                    {"role": "user", "content": prompt},
                ],
            },
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()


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
    if not qdrant_available():
        raise RuntimeError("Qdrant is unavailable.")
    headers = provider_headers(settings.qdrant_api_key)
    with httpx.Client(timeout=httpx.Timeout(30.0), headers=headers) as client:
        response = client.put(
            f"{settings.qdrant_url}/collections/{settings.qdrant_collection}",
            json={"vectors": {"size": dimensions, "distance": "Cosine"}},
        )
        if response.status_code not in {200, 201, 409}:
            response.raise_for_status()


def upsert_qdrant_point(
    point_id: str,
    vector: list[float],
    payload: dict[str, object],
) -> None:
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
) -> list[dict[str, object]]:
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
                        }
                    ]
                },
            },
        )
        if response.status_code == 404:
            return []
        response.raise_for_status()
        return response.json().get("result", [])
