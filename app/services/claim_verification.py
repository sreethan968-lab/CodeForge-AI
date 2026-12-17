"""Code-specific claim verification against the indexed repository.

Every check is deterministic and repository-scoped. Symbol existence alone is
never treated as proof of behavioral correctness, and no confidence scores are
fabricated. Claims are classified as supported, contradicted, or insufficient
evidence, each with supporting source references.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from app.core.database import get_connection
from app.models.code_structure import CodeSymbol
from app.models.repository_file import RepositoryFile, FileContent
from app.services import symbol_storage
from app.services.file_reader import read_file_content
from app.services.file_storage import get_file, list_files

CLAIM_ID_PATTERN = re.compile(r"[A-Za-z0-9_.\-/]+")
LINE_PATTERN = re.compile(r"^\s*(\d+)\s*[-:]\s*(\d+)\s*$")
CITATION_PATTERN = re.compile(r"\[([^\]\r\n]+):(\d+)\]")

Classification = Literal["supported", "contradicted", "insufficient_evidence"]
ClaimType = Literal[
    "file_path",
    "symbol",
    "method",
    "import",
    "line_range",
    "snippet",
    "revision",
    "behavior",
]


class SourceReference:
    """A concrete source location used to support or refute a claim."""

    def __init__(
        self,
        *,
        path: str,
        object_id: str,
        start_line: int | None = None,
        end_line: int | None = None,
        snippet: str | None = None,
        match_type: Literal["exact", "partial", "none"] = "none",
    ) -> None:
        self.path = path
        self.object_id = object_id
        self.start_line = start_line
        self.end_line = end_line
        self.snippet = snippet
        self.match_type = match_type

    def to_dict(self) -> dict[str, object]:
        return {
            "path": self.path,
            "object_id": self.object_id,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "snippet": self.snippet,
            "match_type": self.match_type,
        }


class VerificationResult:
    """The deterministic verification outcome for a single claim."""

    def __init__(
        self,
        *,
        claim_id: str,
        claim_type: ClaimType,
        claim_text: str,
        classification: Classification,
        reason: str,
        evidence: list[SourceReference],
    ) -> None:
        self.claim_id = claim_id
        self.claim_type = claim_type
        self.claim_text = claim_text
        self.classification = classification
        self.reason = reason
        self.evidence = evidence
        self.checked_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict[str, object]:
        return {
            "claim_id": self.claim_id,
            "claim_type": self.claim_type,
            "claim_text": self.claim_text,
            "classification": self.classification,
            "reason": self.reason,
            "evidence": [item.to_dict() for item in self.evidence],
            "checked_at": self.checked_at,
        }


class ClaimVerificationReport:
    """Aggregated verification results for a set of claims."""

    def __init__(self, repository_id: str, results: list[VerificationResult]) -> None:
        self.repository_id = repository_id
        self.results = results
        self.checked_at = datetime.now(timezone.utc).isoformat()

    @property
    def summary(self) -> dict[str, int]:
        counts: dict[str, int] = {
            "supported": 0,
            "contradicted": 0,
            "insufficient_evidence": 0,
        }
        for result in self.results:
            counts[result.classification] += 1
        return counts

    @property
    def has_unsupported_claims(self) -> bool:
        return any(
            result.classification in {"contradicted", "insufficient_evidence"}
            for result in self.results
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "repository_id": self.repository_id,
            "checked_at": self.checked_at,
            "total_claims": len(self.results),
            "summary": self.summary,
            "has_unsupported_claims": self.has_unsupported_claims,
            "results": [result.to_dict() for result in self.results],
        }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _read_lines(
    repository_path: object,
    file: RepositoryFile,
    start_line: int,
    end_line: int,
) -> tuple[bool, list[str]]:
    """Read a line range from a file. Returns (ok, lines) where lines are 1-based
    indexed with a None guard for out-of-range requests."""
    try:
        content: FileContent = read_file_content(repository_path, file)
    except (ValueError, OSError):
        return False, []
    lines = content.content.splitlines()
    if start_line < 1 or end_line < start_line or start_line > len(lines):
        return False, []
    return True, lines[max(0, start_line - 1) : min(len(lines), end_line)]


def _symbol_exists(
    repository_id: str,
    path: str | None,
    name: str,
    kind: str | None = None,
    parent_name: str | None = None,
) -> list[CodeSymbol]:
    return symbol_storage.find_symbols(
        repository_id=repository_id,
        path=path,
        name=name,
        kind=kind,
        parent_name=parent_name,
    )


def verify_claims(
    repository_id: str,
    repository_path: object,
    indexed_files: list[RepositoryFile],
    claims: list[dict[str, object]],
) -> ClaimVerificationReport:
    """Verify repository-scoped claims deterministically.

    Each claim dict must include ``type`` and ``text``. Optional fields depend
    on the claim type: ``path``, ``name``, ``kind``, ``parent_name``,
    ``start_line``, ``end_line``, ``snippet``, ``object_id``, ``module``.
    """
    file_lookup = {file.path: file for file in indexed_files}
    results: list[VerificationResult] = []

    for index, claim in enumerate(claims):
        claim_id = str(claim.get("claim_id") or f"claim-{index + 1}")
        claim_text = str(claim.get("text") or "")
        claim_type = str(claim.get("type") or "behavior")

        if claim_type == "file_path":
            results.append(
                _verify_file_path(
                    repository_id, repository_path, file_lookup, claim_id, claim_text, claim
                )
            )
        elif claim_type == "symbol":
            results.append(
                _verify_symbol(
                    repository_id, claim_id, claim_text, claim
                )
            )
        elif claim_type == "method":
            results.append(
                _verify_method(
                    repository_id, claim_id, claim_text, claim
                )
            )
        elif claim_type == "import":
            results.append(
                _verify_import(
                    repository_id, file_lookup, claim_id, claim_text, claim
                )
            )
        elif claim_type == "line_range":
            results.append(
                _verify_line_range(
                    repository_id, repository_path, file_lookup,
                    claim_id, claim_text, claim,
                )
            )
        elif claim_type == "snippet":
            results.append(
                _verify_snippet(
                    repository_id, repository_path, file_lookup,
                    claim_id, claim_text, claim,
                )
            )
        elif claim_type == "revision":
            results.append(
                _verify_revision(
                    file_lookup, claim_id, claim_text, claim,
                )
            )
        else:
            results.append(
                VerificationResult(
                    claim_id=claim_id,
                    claim_type="behavior",
                    claim_text=claim_text,
                    classification="insufficient_evidence",
                    reason=(
                        "Behavioral correctness cannot be proven from static "
                        "source inspection alone; symbol existence is not "
                        "behavioral evidence and the repository is not executed."
                    ),
                    evidence=[],
                )
            )

    return ClaimVerificationReport(repository_id=repository_id, results=results)


def _make_result(
    *,
    claim_id: str,
    claim_type: ClaimType,
    claim_text: str,
    classification: Classification,
    reason: str,
    evidence: list[SourceReference],
) -> VerificationResult:
    return VerificationResult(
        claim_id=claim_id,
        claim_type=claim_type,
        claim_text=claim_text,
        classification=classification,
        reason=reason,
        evidence=evidence,
    )


def _evidence_for_file(
    file: RepositoryFile,
    start_line: int | None = None,
    end_line: int | None = None,
    match_type: Literal["exact", "partial", "none"] = "none",
    snippet: str | None = None,
) -> list[SourceReference]:
    return [
        SourceReference(
            path=file.path,
            object_id=file.object_id,
            start_line=start_line,
            end_line=end_line,
            snippet=snippet,
            match_type=match_type,
        )
    ]


def _verify_file_path(
    repository_id: str,
    repository_path: object,
    file_lookup: dict[str, RepositoryFile],
    claim_id: str,
    claim_text: str,
    claim: dict[str, object],
) -> VerificationResult:
    path = str(claim.get("path") or claim_text).strip()
    file = file_lookup.get(path)
    if file is None:
        # Path does not exist in the current indexed revision.
        return _make_result(
            claim_id=claim_id,
            claim_type="file_path",
            claim_text=claim_text,
            classification="contradicted",
            reason=(
                f"Referenced path '{path}' is not present in the indexed "
                "repository snapshot."
            ),
            evidence=[],
        )
    return _make_result(
        claim_id=claim_id,
        claim_type="file_path",
        claim_text=claim_text,
        classification="supported",
        reason=(
            f"Referenced path '{path}' exists in the current indexed revision."
        ),
        evidence=_evidence_for_file(file, match_type="exact"),
    )


def _verify_symbol(
    repository_id: str,
    claim_id: str,
    claim_text: str,
    claim: dict[str, object],
) -> VerificationResult:
    name = str(claim.get("name") or claim_text).strip()
    path = claim.get("path")
    kind = claim.get("kind")
    symbols = _symbol_exists(repository_id, path, name, kind)
    if symbols:
        evidence = [
            SourceReference(
                path=symbol.path,
                object_id=symbol.object_id,
                start_line=symbol.start_line,
                end_line=symbol.end_line,
                snippet=symbol.signature,
                match_type="exact",
            )
            for symbol in symbols[:5]
        ]
        return _make_result(
            claim_id=claim_id,
            claim_type="symbol",
            claim_text=claim_text,
            classification="supported",
            reason=(
                f"Symbol '{name}' is declared in the repository index "
                f"({len(symbols)} declaration(s))."
            ),
            evidence=evidence,
        )
    return _make_result(
        claim_id=claim_id,
        claim_type="symbol",
        claim_text=claim_text,
        classification="contradicted",
        reason=(
            f"Symbol '{name}' was not found in the repository symbol index."
        ),
        evidence=[],
    )


def _verify_method(
    repository_id: str,
    claim_id: str,
    claim_text: str,
    claim: dict[str, object],
) -> VerificationResult:
    name = str(claim.get("name") or claim_text).strip()
    parent_name = str(claim.get("parent_name") or "").strip() or None
    path = claim.get("path")
    symbols = _symbol_exists(
        repository_id, path, name, kind="method", parent_name=parent_name
    )
    if symbols:
        evidence = [
            SourceReference(
                path=symbol.path,
                object_id=symbol.object_id,
                start_line=symbol.start_line,
                end_line=symbol.end_line,
                snippet=symbol.signature,
                match_type="exact",
            )
            for symbol in symbols[:5]
        ]
        return _make_result(
            claim_id=claim_id,
            claim_type="method",
            claim_text=claim_text,
            classification="supported",
            reason=(
                f"Method '{name}'"
                + (f" on class '{parent_name}'" if parent_name else "")
                + " is declared in the repository index."
            ),
            evidence=evidence,
        )
    return _make_result(
        claim_id=claim_id,
        claim_type="method",
        claim_text=claim_text,
        classification="contradicted",
        reason=(
            f"Method '{name}'"
            + (f" on class '{parent_name}'" if parent_name else "")
            + " was not found in the repository symbol index."
        ),
        evidence=[],
    )


def _verify_import(
    repository_id: str,
    file_lookup: dict[str, RepositoryFile],
    claim_id: str,
    claim_text: str,
    claim: dict[str, object],
) -> VerificationResult:
    module = str(claim.get("module") or claim_text).strip()
    # An import resolves if a repository file with a matching stem/path exists,
    # or if an import symbol with that name is indexed.
    base = module.rpartition(".")[-1]

    def _path_resembles_module(path: str) -> bool:
        stem = Path(path).stem
        return (
            stem == module
            or stem == base
            or stem.replace("/", ".") == module
            or stem.replace("/", ".") == base
        )

    path_hit = any(_path_resembles_module(path) for path in file_lookup)
    symbols = _symbol_exists(repository_id, None, base, kind="import")
    if path_hit or symbols:
        evidence: list[SourceReference] = []
        if path_hit:
            hit_path = next(path for path in file_lookup if _path_resembles_module(path))
            file = file_lookup[hit_path]
            evidence.append(
                SourceReference(
                    path=file.path,
                    object_id=file.object_id,
                    match_type="exact",
                )
            )
        for symbol in symbols[:3]:
            evidence.append(
                SourceReference(
                    path=symbol.path,
                    object_id=symbol.object_id,
                    start_line=symbol.start_line,
                    end_line=symbol.end_line,
                    snippet=symbol.signature,
                    match_type="exact",
                )
            )
        return _make_result(
            claim_id=claim_id,
            claim_type="import",
            claim_text=claim_text,
            classification="supported",
            reason=f"Import '{module}' resolves to an indexed file or symbol.",
            evidence=evidence,
        )
    return _make_result(
        claim_id=claim_id,
        claim_type="import",
        claim_text=claim_text,
        classification="contradicted",
        reason=f"Import '{module}' does not resolve to an indexed file or symbol.",
        evidence=[],
    )


def _verify_line_range(
    repository_id: str,
    repository_path: object,
    file_lookup: dict[str, RepositoryFile],
    claim_id: str,
    claim_text: str,
    claim: dict[str, object],
) -> VerificationResult:
    path = str(claim.get("path") or claim_text).strip()
    start_line = int(claim.get("start_line") or 1)
    end_line = int(claim.get("end_line") or start_line)
    file = file_lookup.get(path)
    if file is None:
        return _make_result(
            claim_id=claim_id,
            claim_type="line_range",
            claim_text=claim_text,
            classification="contradicted",
            reason=f"File '{path}' is not present in the indexed repository.",
            evidence=[],
        )
    ok, lines = _read_lines(repository_path, file, start_line, end_line)
    if not ok:
        return _make_result(
            claim_id=claim_id,
            claim_type="line_range",
            claim_text=claim_text,
            classification="contradicted",
            reason=(
                f"Line range {start_line}-{end_line} is not readable in "
                f"'{path}'."
            ),
            evidence=_evidence_for_file(file, match_type="none"),
        )
    return _make_result(
        claim_id=claim_id,
        claim_type="line_range",
        claim_text=claim_text,
        classification="supported",
        reason=(
            f"Lines {start_line}-{end_line} of '{path}' are present in the "
            f"current indexed revision."
        ),
        evidence=[
            SourceReference(
                path=file.path,
                object_id=file.object_id,
                start_line=start_line,
                end_line=start_line + len(lines) - 1,
                snippet="\n".join(lines),
                match_type="exact",
            )
        ],
    )


def _verify_snippet(
    repository_id: str,
    repository_path: object,
    file_lookup: dict[str, RepositoryFile],
    claim_id: str,
    claim_text: str,
    claim: dict[str, object],
) -> VerificationResult:
    path = str(claim.get("path") or claim_text).strip()
    snippet = str(claim.get("snippet") or "").strip()
    file = file_lookup.get(path)
    if file is None:
        return _make_result(
            claim_id=claim_id,
            claim_type="snippet",
            claim_text=claim_text,
            classification="contradicted",
            reason=f"File '{path}' is not present in the indexed repository.",
            evidence=[],
        )
    if not snippet:
        return _make_result(
            claim_id=claim_id,
            claim_type="snippet",
            claim_text=claim_text,
            classification="insufficient_evidence",
            reason="No quoted snippet was provided to verify.",
            evidence=[],
        )
    ok, lines = _read_lines(repository_path, file, 1, 10_000)
    if not ok:
        return _make_result(
            claim_id=claim_id,
            claim_type="snippet",
            claim_text=claim_text,
            classification="contradicted",
            reason=f"Unable to read source for '{path}'.",
            evidence=[],
        )
    source = "\n".join(lines)
    normalized_source = _normalize(source)
    normalized_snippet = _normalize(snippet)
    if normalized_snippet and normalized_snippet in normalized_source:
        return _make_result(
            claim_id=claim_id,
            claim_type="snippet",
            claim_text=claim_text,
            classification="supported",
            reason=(
                f"Quoted snippet matches source content in '{path}'."
            ),
            evidence=[
                SourceReference(
                    path=file.path,
                    object_id=file.object_id,
                    snippet=snippet,
                    match_type="exact",
                )
            ],
        )
    return _make_result(
        claim_id=claim_id,
        claim_type="snippet",
        claim_text=claim_text,
        classification="contradicted",
        reason=(
            f"Quoted snippet does not match source content in '{path}'."
        ),
        evidence=[
            SourceReference(
                path=file.path,
                object_id=file.object_id,
                snippet=snippet,
                match_type="none",
            )
        ],
    )


def _verify_revision(
    file_lookup: dict[str, RepositoryFile],
    claim_id: str,
    claim_text: str,
    claim: dict[str, object],
) -> VerificationResult:
    path = str(claim.get("path") or claim_text).strip()
    object_id = str(claim.get("object_id") or "").strip()
    file = file_lookup.get(path)
    if file is None:
        return _make_result(
            claim_id=claim_id,
            claim_type="revision",
            claim_text=claim_text,
            classification="contradicted",
            reason=f"File '{path}' is not present in the indexed repository.",
            evidence=[],
        )
    if object_id and file.object_id == object_id:
        return _make_result(
            claim_id=claim_id,
            claim_type="revision",
            claim_text=claim_text,
            classification="supported",
            reason=(
                f"Object ID for '{path}' matches the current indexed revision."
            ),
            evidence=_evidence_for_file(file, match_type="exact"),
        )
    return _make_result(
        claim_id=claim_id,
        claim_type="revision",
        claim_text=claim_text,
        classification="contradicted",
        reason=(
            f"Object ID for '{path}' does not match the current indexed "
            "revision; the claim references a stale snapshot."
        ),
        evidence=_evidence_for_file(file, match_type="none"),
    )


def extract_citations(answer: str) -> list[dict[str, object]]:
    """Extract [path:line] citation claims from model-generated text."""
    claims: list[dict[str, object]] = []
    for index, match in enumerate(CITATION_PATTERN.finditer(answer)):
        path = match.group(1)
        line = int(match.group(2))
        claims.append(
            {
                "claim_id": f"citation-{index + 1}",
                "type": "line_range",
                "text": f"[{path}:{line}]",
                "path": path,
                "start_line": line,
                "end_line": line,
            }
        )
    return claims


def verify_answer(
    repository_id: str,
    repository_path: object,
    indexed_files: list[RepositoryFile],
    answer: str,
    structured_claims: list[dict[str, object]] | None = None,
) -> ClaimVerificationReport:
    """Verify an LLM answer: explicit structured claims plus extracted citations.

    Citations found in the answer are verified as line-range claims. Structured
    claims (file_path, symbol, method, import, snippet, revision, behavior) are
    verified in addition.
    """
    claims: list[dict[str, object]] = list(structured_claims or [])
    claims.extend(extract_citations(answer))
    return verify_claims(
        repository_id=repository_id,
        repository_path=repository_path,
        indexed_files=indexed_files,
        claims=claims,
    )
