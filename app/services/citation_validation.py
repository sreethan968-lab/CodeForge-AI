"""Verify model-emitted source locations against retrieved evidence."""

import re
from collections.abc import Sequence

from app.models.ai import Citation
from app.models.search import SearchResult


CITATION_PATTERN = re.compile(r"\[([^\]\r\n]+):(\d+)\]")


def validate_answer_citations(
    answer: str,
    citations: Sequence[Citation | SearchResult],
) -> str:
    allowed: dict[str, list[tuple[int, int]]] = {}
    for citation in citations:
        end_line = (
            citation.end_line
            if isinstance(citation, Citation)
            else citation.start_line
        )
        allowed.setdefault(citation.path, []).append(
            (citation.start_line, end_line)
        )

    def replace(match: re.Match[str]) -> str:
        path = match.group(1)
        line = int(match.group(2))
        ranges = allowed.get(path, [])
        if not any(start <= line <= end for start, end in ranges):
            return ""
        return match.group(0)

    validated = CITATION_PATTERN.sub(replace, answer).strip()
    if citations and not CITATION_PATTERN.search(validated):
        source_list = ", ".join(
            f"[{citation.path}:{citation.start_line}]"
            for citation in citations[:5]
        )
        validated = f"{validated}\n\nSources: {source_list}".strip()
    return validated


def citations_in_context(
    citations: Sequence[Citation],
    context: Sequence[tuple[str, int, str]],
) -> list[Citation]:
    context_by_location = {
        (path, start_line): snippet
        for path, start_line, snippet in context
    }
    bounded: list[Citation] = []
    for citation in citations:
        snippet = context_by_location.get((citation.path, citation.start_line))
        if not snippet:
            continue
        visible_lines = len(snippet.splitlines())
        bounded.append(citation.model_copy(update={
            "end_line": min(
                citation.end_line,
                citation.start_line + visible_lines - 1,
            ),
            "snippet": snippet,
        }))
    return bounded
