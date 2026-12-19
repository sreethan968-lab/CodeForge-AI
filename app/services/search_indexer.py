"""Local BM25-style repository code search."""

import math
import re
import subprocess
from collections import Counter
from pathlib import Path

from app.core.database import get_connection
from app.models.repository_file import RepositoryFile
from app.models.search import SearchResult, SearchSummary
from app.services.file_reader import read_file_content
from app.services.symbol_storage import get_file_structure


TOKEN_PATTERN = re.compile(r"[A-Za-z0-9]+")
TOKEN_ALIASES = {
    "generated": "generate",
    "generating": "generate",
    "implemented": "implement",
    "implementing": "implement",
    "indexed": "index",
    "indexing": "index",
    "ranked": "rank",
    "ranking": "rank",
    "retrieval": "search",
    "retrieve": "search",
    "retrieving": "search",
    "stored": "store",
    "storing": "store",
}


def tokenize(text: str) -> list[str]:
    terms: list[str] = []
    for raw in text.split():
        expanded = re.sub(
            r"([a-z0-9])([A-Z])",
            r"\1 \2",
            raw,
        ).replace("_", " ").replace("-", " ")
        for token in TOKEN_PATTERN.findall(expanded):
            normalized = token.lower()
            if len(normalized) <= 1:
                continue
            if normalized.endswith("ies") and len(normalized) > 5:
                normalized = normalized[:-3] + "y"
            elif normalized.endswith(("ches", "shes", "xes", "zes", "sses")):
                normalized = normalized[:-2]
            elif (
                normalized.endswith("s")
                and len(normalized) > 4
                and not normalized.endswith(("ss", "us", "is"))
            ):
                normalized = normalized[:-1]
            terms.append(TOKEN_ALIASES.get(normalized, normalized))
    return terms


def build_search_text(
    repository_id: str,
    file: RepositoryFile,
    content: str,
) -> str:
    parts = [
        file.path,
        file.path,
        file.language,
        content,
    ]
    structure = get_file_structure(repository_id, file.path)
    if structure is not None:
        for symbol in structure.symbols:
            parts.extend([
                symbol.name,
                symbol.name,
                symbol.signature,
                symbol.kind,
            ])
    return "\n".join(parts)


def save_search_documents(
    repository_id: str,
    documents: list[tuple[str, str, str, str]],
    replace: bool = True,
) -> None:
    with get_connection() as connection:
        if replace:
            connection.execute(
                """
                DELETE FROM repository_search_documents
                WHERE repository_id = ?
                """,
                (repository_id,),
            )
        connection.executemany(
            """
            INSERT INTO repository_search_documents (
                repository_id, path, object_id, language, search_text
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(repository_id, path) DO UPDATE SET
                object_id = excluded.object_id,
                language = excluded.language,
                search_text = excluded.search_text
            """,
            [
                (repository_id, path, object_id, language, text)
                for path, object_id, language, text in documents
            ],
        )


def index_repository_search(
    repository_id: str,
    repository_path: Path,
    files: list[RepositoryFile],
) -> SearchSummary:
    documents: list[tuple[str, str, str, str]] = []
    skipped = 0

    for file in files:
        if not file.is_readable:
            skipped += 1
            continue

        try:
            content = read_file_content(repository_path, file)
        except (ValueError, subprocess.TimeoutExpired, subprocess.CalledProcessError):
            skipped += 1
            continue

        documents.append((
            file.path,
            file.object_id,
            file.language,
            build_search_text(repository_id, file, content.content),
        ))

    save_search_documents(repository_id, documents)
    return SearchSummary(
        repository_id=repository_id,
        indexed_files=len(documents),
        skipped_files=skipped,
    )


def index_search_files(
    repository_id: str,
    repository_path: Path,
    files: list[RepositoryFile],
) -> SearchSummary:
    documents: list[tuple[str, str, str, str]] = []
    skipped = 0
    for file in files:
        if not file.is_readable:
            skipped += 1
            continue
        try:
            content = read_file_content(repository_path, file)
        except (
            ValueError,
            subprocess.TimeoutExpired,
            subprocess.CalledProcessError,
        ):
            skipped += 1
            continue
        documents.append((
            file.path,
            file.object_id,
            file.language,
            build_search_text(repository_id, file, content.content),
        ))

    save_search_documents(repository_id, documents, replace=False)
    return SearchSummary(
        repository_id=repository_id,
        indexed_files=len(documents),
        skipped_files=skipped,
    )


def get_search_documents(
    repository_id: str,
    indexed_files: list[RepositoryFile],
) -> list[dict[str, str]]:
    revisions = {file.path: file.object_id for file in indexed_files}
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT path, object_id, language, search_text
            FROM repository_search_documents
            WHERE repository_id = ?
            """,
            (repository_id,),
        ).fetchall()

    return [
        dict(row)
        for row in rows
        if revisions.get(row["path"]) == row["object_id"]
    ]


def find_snippet(
    content: str,
    query_terms: set[str],
) -> tuple[int, str]:
    lines = content.splitlines()
    best_index = 0
    best_score = -1

    for index, line in enumerate(lines):
        line_terms = set(tokenize(line))
        score = len(query_terms.intersection(line_terms))
        if score > best_score:
            best_index = index
            best_score = score

    if not lines:
        return 1, ""

    start = max(0, best_index - 1)
    end = min(len(lines), best_index + 2)
    return best_index + 1, "\n".join(lines[start:end])


class _Bm25Index:
    """Pre-tokenized BM25 index preserving the existing scoring formula."""

    def __init__(
        self,
        documents: list[dict[str, str]],
        counts: list[Counter[str]],
        lengths: list[int],
        average_length: float,
        document_frequency: Counter[str],
    ) -> None:
        self.documents = documents
        self.counts = counts
        self.lengths = lengths
        self.average_length = average_length
        self.document_frequency = document_frequency

    def search(
        self,
        query: str,
        limit: int,
        repository_path: Path,
        indexed_files: list[RepositoryFile],
        include_snippets: bool,
    ) -> list[SearchResult]:
        query_terms = set(tokenize(query))
        if not query_terms:
            return []

        k1 = 1.5
        b = 0.75
        ranked: list[tuple[float, dict[str, str]]] = []
        for doc_index, counts in enumerate(self.counts):
            score = 0.0
            for term in query_terms:
                frequency = counts.get(term, 0)
                if frequency == 0:
                    continue
                idf = math.log(
                    1.0
                    + (
                        len(self.documents)
                        - self.document_frequency[term]
                        + 0.5
                    )
                    / (self.document_frequency[term] + 0.5)
                )
                denominator = frequency + k1 * (
                    1.0
                    - b
                    + b * self.lengths[doc_index] / max(self.average_length, 1.0)
                )
                score += idf * (frequency * (k1 + 1.0)) / denominator
            if score > 0:
                ranked.append((score, self.documents[doc_index]))

        ranked.sort(
            key=lambda item: (-item[0], item[1]["path"].lower()),
        )

        results: list[SearchResult] = []
        file_lookup = {file.path: file for file in indexed_files}
        for score, document in ranked[:limit]:
            file = file_lookup[document["path"]]
            start_line = 1
            snippet = ""
            if include_snippets:
                try:
                    content = read_file_content(repository_path, file)
                    start_line, snippet = find_snippet(
                        content.content,
                        query_terms,
                    )
                except (
                    ValueError,
                    subprocess.TimeoutExpired,
                    subprocess.CalledProcessError,
                ):
                    snippet = document["search_text"][:300]

            results.append(SearchResult(
                repository_id=document["repository_id"],
                path=document["path"],
                object_id=document["object_id"],
                language=document["language"],
                score=round(score, 6),
                start_line=start_line,
                snippet=snippet,
            ))

        return results


_BM25_INDEX_CACHE: dict[tuple[str, tuple[tuple[str, str], ...]], _Bm25Index] = {}
_BM25_INDEX_CACHE_LIMIT = 4


def _get_bm25_index(
    repository_id: str,
    indexed_files: list[RepositoryFile],
) -> _Bm25Index:
    revisions = tuple(
        sorted((file.path, file.object_id) for file in indexed_files)
    )
    key = (repository_id, revisions)
    cached = _BM25_INDEX_CACHE.get(key)
    if cached is not None:
        return cached

    documents = get_search_documents(repository_id, indexed_files)
    for document in documents:
        document["repository_id"] = repository_id
    counts = [Counter(tokenize(document["search_text"])) for document in documents]
    lengths = [sum(counts_for_document.values()) for counts_for_document in counts]
    average_length = sum(lengths) / len(lengths) if lengths else 0.0
    document_frequency: Counter[str] = Counter()
    for counts_for_document in counts:
        document_frequency.update(counts_for_document.keys())

    index = _Bm25Index(
        documents,
        counts,
        lengths,
        average_length,
        document_frequency,
    )
    _BM25_INDEX_CACHE[key] = index
    while len(_BM25_INDEX_CACHE) > _BM25_INDEX_CACHE_LIMIT:
        _BM25_INDEX_CACHE.pop(next(iter(_BM25_INDEX_CACHE)))
    return index


def search_repository(
    repository_id: str,
    repository_path: Path,
    indexed_files: list[RepositoryFile],
    query: str,
    limit: int = 20,
    include_snippets: bool = True,
) -> list[SearchResult]:
    return _get_bm25_index(repository_id, indexed_files).search(
        query,
        limit,
        repository_path,
        indexed_files,
        include_snippets,
    )
