"""Model citation validation tests."""

from app.models.ai import Citation
from app.models.search import SearchResult
from app.services.citation_validation import (
    citations_in_context,
    validate_answer_citations,
)


def test_removes_unverified_source_locations_and_adds_real_sources() -> None:
    citations = [
        Citation(
            repository_id="a" * 32,
            path="app/main.py",
            object_id="b" * 40,
            language="Python",
            start_line=10,
            end_line=20,
            snippet="def main(): pass",
        )
    ]

    answer = validate_answer_citations(
        "It starts in [missing.py:99] and calls [app/main.py:12].",
        citations,
    )

    assert "[missing.py:99]" not in answer
    assert "[app/main.py:12]" in answer


def test_adds_verifiable_sources_when_model_omits_citations() -> None:
    citations = [
        Citation(
            repository_id="a" * 32,
            path="app/main.py",
            object_id="b" * 40,
            language="Python",
            start_line=10,
            end_line=20,
            snippet="def main(): pass",
        )
    ]

    answer = validate_answer_citations("The code has a main function.", citations)

    assert "Sources: [app/main.py:10]" in answer


def test_workflow_evidence_only_verifies_search_result_anchor_line() -> None:
    evidence = [
        SearchResult(
            repository_id="a" * 32,
            path="app/main.py",
            object_id="b" * 40,
            language="Python",
            score=1.0,
            start_line=10,
            snippet="def main(): pass",
        )
    ]

    answer = validate_answer_citations(
        "Verified [app/main.py:10], unsupported [app/main.py:11].",
        evidence,
    )

    assert "[app/main.py:10]" in answer
    assert "[app/main.py:11]" not in answer


def test_citation_ranges_are_limited_to_context_sent_to_the_model() -> None:
    citation = Citation(
        repository_id="a" * 32,
        path="app/main.py",
        object_id="b" * 40,
        language="Python",
        start_line=10,
        end_line=20,
        snippet="original source",
    )
    visible = citations_in_context(
        [citation],
        [("app/main.py", 10, "line 10\nline 11")],
    )

    assert visible[0].end_line == 11
    answer = validate_answer_citations(
        "Cites [app/main.py:12].",
        visible,
    )
    assert "[app/main.py:12]" not in answer
