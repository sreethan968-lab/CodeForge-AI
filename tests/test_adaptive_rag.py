"""Adaptive hybrid RAG tests: bounded retries, verification, abstention."""

from pathlib import Path

import pytest

from app.core import database
from app.models.ai import Citation
from app.models.repository_file import RepositoryFile
from app.agents import rag_graph
from app.services.ai_provider import LLMGeneration
from app.services.claim_verification import (
    ClaimVerificationReport,
    VerificationResult,
)


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    """Give each test an initialized database so refine-time symbol lookups work in CI."""

    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "codeforge.db")
    database.initialize_database()


def _generation(content: str = "The function foo is defined in src/example.py.") -> LLMGeneration:
    return LLMGeneration(
        content=content,
        input_tokens=0,
        output_tokens=0,
        total_tokens=0,
        provider="ollama",
        model="qwen2.5-coder:7b",
        latency_ms=1.0,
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


def _report(unsupported: bool) -> ClaimVerificationReport:
    results = []
    if unsupported:
        results.append(
            VerificationResult(
                claim_id="c1",
                claim_type="symbol",
                claim_text="foo",
                classification="contradicted",
                reason="Symbol foo was not found in the repository symbol index.",
                evidence=[],
            )
        )
    return ClaimVerificationReport(repository_id="r" * 32, results=results)


def _install_mocks(monkeypatch, verify_sequence):
    calls = {"retrieve": 0, "generate": 0, "verify": 0}
    verify_iter = iter(verify_sequence)

    def fake_retrieve(*args, **kwargs):
        calls["retrieve"] += 1
        return "hybrid", [_citation()]

    def fake_generate(question, context, **kwargs):
        calls["generate"] += 1
        return _generation()

    def fake_verify(*args, **kwargs):
        calls["verify"] += 1
        return next(verify_iter)

    monkeypatch.setattr(rag_graph, "retrieve_hybrid", fake_retrieve)
    monkeypatch.setattr(rag_graph, "generate_answer", fake_generate)
    monkeypatch.setattr(rag_graph, "search_repository", lambda *a, **k: [])
    monkeypatch.setattr(rag_graph, "llm_available", lambda: True)
    monkeypatch.setattr(rag_graph, "verify_answer", fake_verify)
    return calls


def test_sufficient_evidence_ends_without_retry(monkeypatch):
    calls = _install_mocks(monkeypatch, [_report(False)])

    response = rag_graph.run_rag_graph(
        "r" * 32, Path("."), [_file()], "Where is foo defined?"
    )

    assert calls["retrieve"] == 1
    assert calls["generate"] == 1
    assert calls["verify"] == 1
    assert "The function foo is defined in src/example.py." in response.answer
    assert response.retry_count == 0
    assert response.sufficient_evidence is True
    assert response.abstained is False


def test_insufficient_evidence_refines_and_retries_once(monkeypatch):
    calls = _install_mocks(monkeypatch, [_report(True), _report(False)])

    response = rag_graph.run_rag_graph(
        "r" * 32, Path("."), [_file()], "Where is foo defined?"
    )

    assert calls["retrieve"] == 2
    assert calls["verify"] == 2
    assert response.retry_count == 1
    assert response.sufficient_evidence is True
    assert response.abstained is False


def test_retries_exhausted_leads_to_abstention(monkeypatch):
    calls = _install_mocks(monkeypatch, [_report(True), _report(True), _report(True)])

    response = rag_graph.run_rag_graph(
        "r" * 32, Path("."), [_file()], "Where is foo defined?"
    )

    # Initial + 2 bounded retries = 3 retrievals.
    assert calls["retrieve"] == 3
    assert calls["verify"] == 3
    assert response.retry_count == 2
    assert response.sufficient_evidence is False
    assert response.abstained is True
    assert "Evidence-aware abstention" in response.answer


def _citation_for(path: str, start_line: int = 1) -> Citation:
    return Citation(
        repository_id="r" * 32,
        path=path,
        object_id="b" * 40,
        language="Python",
        start_line=start_line,
        end_line=start_line,
        snippet=f"# {path}",
    )


def test_retry_preserves_initial_hybrid_citations(monkeypatch):
    calls = {"retrieve": 0}

    def fake_retrieve(*args, **kwargs):
        calls["retrieve"] += 1
        path = "src/first.py" if calls["retrieve"] == 1 else "src/second.py"
        return "hybrid", [_citation_for(path)]

    monkeypatch.setattr(rag_graph, "retrieve_hybrid", fake_retrieve)
    monkeypatch.setattr(rag_graph, "generate_answer", lambda *a, **k: _generation())
    monkeypatch.setattr(rag_graph, "search_repository", lambda *a, **k: [])
    monkeypatch.setattr(rag_graph, "llm_available", lambda: True)
    verify_iter = iter([_report(True), _report(False)])

    def fake_verify(*args, **kwargs):
        return next(verify_iter)

    monkeypatch.setattr(rag_graph, "verify_answer", fake_verify)

    response = rag_graph.run_rag_graph(
        "r" * 32, Path("."), [_file()], "Where is foo defined?"
    )

    paths = {citation.path for citation in response.citations}
    assert "src/first.py" in paths
    assert "src/second.py" in paths
    assert response.retry_count == 1
    retry_step = [
        step for step in response.retrieval_trace if step.get("step") == "retrieve" and step.get("trigger") == "retry"
    ][-1]
    assert retry_step["previous_citation_count"] == 1
    assert retry_step["fresh_citation_count"] == 1
    assert retry_step["merged_from_previous"] == 1


def test_no_citations_skips_synthesis_and_verification(monkeypatch):
    calls = {"generate": 0, "verify": 0}
    monkeypatch.setattr(rag_graph, "retrieve_hybrid", lambda *a, **k: ("lexical", []))
    monkeypatch.setattr(
        rag_graph,
        "generate_answer",
        lambda *a, **k: (calls.__setitem__("generate", calls["generate"] + 1), "x")[1],
    )
    monkeypatch.setattr(rag_graph, "search_repository", lambda *a, **k: [])
    monkeypatch.setattr(rag_graph, "llm_available", lambda: True)
    monkeypatch.setattr(rag_graph, "verify_answer", fake_verify := lambda *a, **k: _report(False))

    response = rag_graph.run_rag_graph(
        "r" * 32, Path("."), [_file()], "Where is foo defined?"
    )

    assert calls["generate"] == 0
    assert calls["verify"] == 0
    assert response.sufficient_evidence is False
    assert "Evidence-aware abstention (no evidence)" in response.answer
    assert "no repository evidence was retrieved" in response.answer


def test_no_llm_available_returns_grounded_evidence_only(monkeypatch):
    monkeypatch.setattr(rag_graph, "retrieve_hybrid", lambda *a, **k: ("hybrid", [_citation()]))
    monkeypatch.setattr(rag_graph, "search_repository", lambda *a, **k: [])
    monkeypatch.setattr(rag_graph, "llm_available", lambda: False)
    monkeypatch.setattr(rag_graph, "verify_answer", lambda *a, **k: _report(False))

    response = rag_graph.run_rag_graph(
        "r" * 32, Path("."), [_file()], "Where is foo defined?"
    )

    assert "No LLM is available" in response.answer
    assert response.generation_ms == 0.0
