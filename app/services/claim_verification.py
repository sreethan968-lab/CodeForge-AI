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
BACKTICK_PATTERN = re.compile(r"`([^`\n]+)`")
FENCED_CODE_PATTERN = re.compile(r"```[^\n]*\n(.*?)```", re.S)
BARE_PATH_PATTERN = re.compile(
    r"(?<![\w./-])(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\."
    r"(?:py|pyi|js|jsx|ts|tsx|java|kt|go|rs|c|h|cpp|cc|cxx|cs|rb|php|sh|yml|yaml|json|toml|md|css|html|txt|ini|conf)"
    r"(?![\w-])"
)
SYMBOL_AFTER_KIND_PATTERN = re.compile(
    r"\b(?:function|method|class|interface)\s+[`\"']?([A-Za-z_][\w.]*)"
)
SYMBOL_BEFORE_KIND_PATTERN = re.compile(
    r"\b([A-Za-z_][\w.]*)\s+(?:function|method|class|interface)\b"
)
BACKTICK_IDENTIFIER_PATTERN = re.compile(r"`([A-Za-z_][\w]*)`")
IMPORT_PATTERN = re.compile(
    r"\bfrom\s+([A-Za-z_][\w.]*)\s+import\s+([A-Za-z_]\w*(?:\s*,?\s*[A-Za-z_]\w*)*)"
    r"|\bimport\s+([A-Za-z_][\w.]*)"
)
SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+")
CODE_PATH_EXTENSIONS = {
    ".py", ".pyi", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".go",
    ".rs", ".c", ".h", ".cpp", ".cc", ".cxx", ".cs", ".rb", ".php", ".sh",
    ".yml", ".yaml", ".json", ".toml", ".md", ".css", ".html", ".txt",
    ".ini", ".conf",
}
COMMON_TERMS = {
    "dict", "list", "tuple", "set", "str", "int", "float", "bool", "bytes",
    "object", "type", "callable", "generator", "iterator", "none", "true",
    "false", "any", "optional", "union", "and", "the", "what", "is", "are",
    "was", "were", "in", "on", "of", "for", "to", "does", "do", "which",
    "where", "how", "not", "no", "it", "this", "that", "also", "with", "within",
    "without", "using", "use", "from", "by", "as", "into", "your", "we",
    "you", "provides", "defines", "handles", "supports", "allows", "returns",
    "takes", "accepts", "represents", "contains", "includes", "called",
    "named", "been", "being", "has", "have", "will", "would", "can",
    "could", "should", "may", "might", "must", "than", "then", "thus",
    "therefore", "when", "where", "which", "who", "whom", "whose", "why",
    "function", "method", "class", "interface",
}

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
        blocking: bool = True,
        claim_path: str | None = None,
        claim_name: str | None = None,
    ) -> None:
        self.claim_id = claim_id
        self.claim_type = claim_type
        self.claim_text = claim_text
        self.classification = classification
        self.reason = reason
        self.evidence = evidence
        self.blocking = blocking
        self.claim_path = claim_path
        self.claim_name = claim_name
        self.checked_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict[str, object]:
        return {
            "claim_id": self.claim_id,
            "claim_type": self.claim_type,
            "claim_text": self.claim_text,
            "classification": self.classification,
            "reason": self.reason,
            "evidence": [item.to_dict() for item in self.evidence],
            "blocking": self.blocking,
            "claim_path": self.claim_path,
            "claim_name": self.claim_name,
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

    @property
    def blocking_unsupported_claims(self) -> list[VerificationResult]:
        return [
            result
            for result in self.results
            if result.blocking
            and result.classification in {"contradicted", "insufficient_evidence"}
        ]

    @property
    def has_blocking_unsupported_claims(self) -> bool:
        return bool(self.blocking_unsupported_claims)

    def to_dict(self) -> dict[str, object]:
        return {
            "repository_id": self.repository_id,
            "checked_at": self.checked_at,
            "total_claims": len(self.results),
            "summary": self.summary,
            "blocking_unsupported_claims": len(self.blocking_unsupported_claims),
            "has_unsupported_claims": self.has_unsupported_claims,
            "has_blocking_unsupported_claims": self.has_blocking_unsupported_claims,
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


def _resolve_claim_path(
    claim: dict[str, object],
    file_lookup: dict[str, RepositoryFile],
) -> dict[str, object]:
    path = claim.get("path")
    if not path:
        return claim
    path = str(path)
    if path in file_lookup:
        return claim
    matches = [
        file.path
        for file in file_lookup.values()
        if file.path == path or file.path.endswith("/" + path)
    ]
    if len(matches) == 1:
        resolved = dict(claim)
        resolved["path"] = matches[0]
        return resolved
    return claim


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
    Relative paths are resolved to a unique indexed file when possible.
    """
    file_lookup = {file.path: file for file in indexed_files}
    results: list[VerificationResult] = []

    for index, original_claim in enumerate(claims):
        claim = _resolve_claim_path(original_claim, file_lookup)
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
                    repository_id,
                    file_lookup,
                    claim_id,
                    claim_text,
                    claim,
                )
            )
        elif claim_type == "method":
            results.append(
                _verify_method(
                    repository_id,
                    file_lookup,
                    claim_id,
                    claim_text,
                    claim,
                )
            )
        elif claim_type == "import":
            results.append(
                _verify_import(
                    repository_id,
                    repository_path,
                    file_lookup,
                    claim_id,
                    claim_text,
                    claim,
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
                    blocking=False,
                )
            )

    for claim, result in zip(claims, results):
        result.claim_path = claim.get("path")
        result.claim_name = claim.get("name") or claim.get("module")

    return ClaimVerificationReport(repository_id=repository_id, results=results)


def _make_result(
    *,
    claim_id: str,
    claim_type: ClaimType,
    claim_text: str,
    classification: Classification,
    reason: str,
    evidence: list[SourceReference],
    blocking: bool = True,
    claim_path: str | None = None,
    claim_name: str | None = None,
) -> VerificationResult:
    return VerificationResult(
        claim_id=claim_id,
        claim_type=claim_type,
        claim_text=claim_text,
        classification=classification,
        reason=reason,
        evidence=evidence,
        blocking=blocking,
        claim_path=claim_path,
        claim_name=claim_name,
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
        # A bare filename such as __init__.py may name any number of indexed
        # files. Treat it as ambiguous (non-blocking) rather than a repository
        # contradiction when matches exist; only an unknown basename is contradicted.
        basename = path.rsplit("/", 1)[-1]
        matches = [
            candidate
            for candidate in file_lookup
            if candidate.rsplit("/", 1)[-1] == basename
        ]
        if len(matches) == 1:
            resolved = file_lookup[matches[0]]
            return _make_result(
                claim_id=claim_id,
                claim_type="file_path",
                claim_text=claim_text,
                classification="supported",
                reason=(
                    f"Referenced basename '{basename}' resolves to the single "
                    f"indexed file '{matches[0]}'."
                ),
                evidence=_evidence_for_file(resolved, match_type="basename"),
            )
        if len(matches) > 1:
            return _make_result(
                claim_id=claim_id,
                claim_type="file_path",
                claim_text=claim_text,
                classification="insufficient_evidence",
                reason=(
                    f"Referenced basename '{basename}' matches {len(matches)} "
                    "indexed files; the path is ambiguous, so this is not a "
                    "repository contradiction."
                ),
                evidence=[],
                blocking=False,
            )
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


def _analysis_status(repository_id: str, path: str) -> tuple[str, object | None]:
    structure = symbol_storage.get_file_structure(repository_id, path)
    if structure is None:
        return "missing_analysis", None
    return str(structure.status), structure


def _top_level_exists(repository_id: str, top: str) -> bool:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT COUNT(*) FROM repository_files "
            "WHERE repository_id=? AND (path LIKE ? OR path LIKE ?)",
            (repository_id, top + "/%", top + ".py"),
        ).fetchone()
    return bool(row and row[0] > 0)


def _python_analysis_complete(repository_id: str) -> bool:
    with get_connection() as connection:
        total = connection.execute(
            "SELECT COUNT(*) FROM repository_files "
            "WHERE repository_id=? AND lower(path) LIKE '%.py'",
            (repository_id,),
        ).fetchone()[0]
        parsed = connection.execute(
            "SELECT COUNT(DISTINCT path) FROM repository_file_analysis "
            "WHERE repository_id=? AND status='parsed' AND lower(path) LIKE '%.py'",
            (repository_id,),
        ).fetchone()[0]
    return total > 0 and total == parsed


def _verify_symbol(
    repository_id: str,
    file_lookup: dict[str, RepositoryFile],
    claim_id: str,
    claim_text: str,
    claim: dict[str, object],
) -> VerificationResult:
    name = str(claim.get("name") or claim_text).strip()
    module = claim.get("module")
    path = claim.get("path")
    presumed_present = bool(claim.get("presumed_present", True))
    if path is None and module:
        module = str(module)
        module_file = _resolve_module_file(file_lookup, module)
        if module_file is not None:
            path = module_file
        else:
            top = module.split(".")[0]
            if not presumed_present:
                return _make_result(
                    claim_id=claim_id,
                    claim_type="symbol",
                    claim_text=claim_text,
                    classification="insufficient_evidence",
                    reason=(
                        f"Module '{module}' is not present in the indexed "
                        f"repository and may be external; symbol '{name}' "
                        "was not treated as a repository contradiction."
                    ),
                    evidence=[],
                    blocking=False,
                )
            if _top_level_exists(repository_id, top):
                return _make_result(
                    claim_id=claim_id,
                    claim_type="symbol",
                    claim_text=claim_text,
                    classification="contradicted",
                    reason=(
                        f"Module '{module}' is not present in the indexed "
                        f"repository, so symbol '{name}' cannot exist there."
                    ),
                    evidence=[],
                )
            return _make_result(
                claim_id=claim_id,
                claim_type="symbol",
                claim_text=claim_text,
                classification="insufficient_evidence",
                reason=(
                    f"Module '{module}' is not present in the indexed repository "
                    f"and may be external; symbol '{name}' absence cannot be "
                    "verified without a repository-scoped module."
                ),
                evidence=[],
            )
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
    if path:
        path = str(path)
        file = file_lookup.get(path)
        if file is None:
            return _make_result(
                claim_id=claim_id,
                claim_type="symbol",
                claim_text=claim_text,
                classification="contradicted",
                reason=f"Referenced path '{path}' is not present in the indexed repository.",
                evidence=[],
            )
        status, _ = _analysis_status(repository_id, path)
        if status == "parsed":
            if presumed_present:
                return _make_result(
                    claim_id=claim_id,
                    claim_type="symbol",
                    claim_text=claim_text,
                    classification="contradicted",
                    reason=(
                        f"Symbol '{name}' was not found in parsed file '{path}'; "
                        "the file analysis is complete."
                    ),
                    evidence=_evidence_for_file(file, match_type="none"),
                )
            return _make_result(
                claim_id=claim_id,
                claim_type="symbol",
                claim_text=claim_text,
                classification="insufficient_evidence",
                reason=(
                    f"Symbol '{name}' was not found in parsed file '{path}'; "
                    "it may be imported or external, so this is not treated "
                    "as a repository contradiction."
                ),
                evidence=_evidence_for_file(file, match_type="none"),
                blocking=False,
            )
        return _make_result(
            claim_id=claim_id,
            claim_type="symbol",
            claim_text=claim_text,
            classification="insufficient_evidence",
            reason=(
                f"Symbol '{name}' was not found, but file analysis for "
                f"'{path}' has status '{status}'. Absence cannot be verified "
                "while indexing or parsing is incomplete or unsupported."
            ),
            evidence=_evidence_for_file(file, match_type="none"),
            blocking=presumed_present,
        )
    if presumed_present:
        if _python_analysis_complete(repository_id):
            return _make_result(
                claim_id=claim_id,
                claim_type="symbol",
                claim_text=claim_text,
                classification="contradicted",
                reason=(
                    f"Symbol '{name}' was not found in any parsed Python file; "
                    "all Python files in the repository have completed analysis."
                ),
                evidence=[],
            )
        return _make_result(
            claim_id=claim_id,
            claim_type="symbol",
            claim_text=claim_text,
            classification="insufficient_evidence",
            reason=(
                f"Symbol '{name}' was not found in the global symbol index, and "
                "not all Python files have completed analysis. Verified absence "
                "cannot be distinguished from incomplete indexing."
            ),
            evidence=[],
        )
    return _make_result(
        claim_id=claim_id,
        claim_type="symbol",
        claim_text=claim_text,
        classification="insufficient_evidence",
        reason=(
            f"Symbol '{name}' was not found in the global symbol index; "
            "it may be external or imported, so this is not treated as a "
            "repository contradiction."
        ),
        evidence=[],
        blocking=False,
    )


def _verify_method(
    repository_id: str,
    file_lookup: dict[str, RepositoryFile],
    claim_id: str,
    claim_text: str,
    claim: dict[str, object],
) -> VerificationResult:
    name = str(claim.get("name") or claim_text).strip()
    parent_name = str(claim.get("parent_name") or "").strip() or None
    module = claim.get("module")
    path = claim.get("path")
    presumed_present = bool(claim.get("presumed_present", True))
    if path is None and module:
        module = str(module)
        module_file = _resolve_module_file(file_lookup, module)
        if module_file is not None:
            path = module_file
        else:
            top = module.split(".")[0]
            if not presumed_present:
                return _make_result(
                    claim_id=claim_id,
                    claim_type="method",
                    claim_text=claim_text,
                    classification="insufficient_evidence",
                    reason=(
                        f"Module '{module}' is not present in the indexed "
                        f"repository and may be external; method '{name}' "
                        "was not treated as a repository contradiction."
                    ),
                    evidence=[],
                    blocking=False,
                )
            if _top_level_exists(repository_id, top):
                return _make_result(
                    claim_id=claim_id,
                    claim_type="method",
                    claim_text=claim_text,
                    classification="contradicted",
                    reason=(
                        f"Module '{module}' is not present in the indexed "
                        f"repository, so method '{name}' cannot exist there."
                    ),
                    evidence=[],
                )
            return _make_result(
                claim_id=claim_id,
                claim_type="method",
                claim_text=claim_text,
                classification="insufficient_evidence",
                reason=(
                    f"Module '{module}' is not present in the indexed repository "
                    f"and may be external; method '{name}' absence cannot be "
                    "verified without a repository-scoped module."
                ),
                evidence=[],
            )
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
    if path:
        path = str(path)
        file = file_lookup.get(path)
        if file is None:
            return _make_result(
                claim_id=claim_id,
                claim_type="method",
                claim_text=claim_text,
                classification="contradicted",
                reason=f"Referenced path '{path}' is not present in the indexed repository.",
                evidence=[],
            )
        status, _ = _analysis_status(repository_id, path)
        if status == "parsed":
            if presumed_present:
                return _make_result(
                    claim_id=claim_id,
                    claim_type="method",
                    claim_text=claim_text,
                    classification="contradicted",
                    reason=(
                        f"Method '{name}'"
                        + (f" on class '{parent_name}'" if parent_name else "")
                        + f" was not found in parsed file '{path}'; the file analysis is complete."
                    ),
                    evidence=_evidence_for_file(file, match_type="none"),
                )
            return _make_result(
                claim_id=claim_id,
                claim_type="method",
                claim_text=claim_text,
                classification="insufficient_evidence",
                reason=(
                    f"Method '{name}'"
                    + (f" on class '{parent_name}'" if parent_name else "")
                    + f" was not found in parsed file '{path}'; it may be imported "
                    "or external, so this is not treated as a repository contradiction."
                ),
                evidence=_evidence_for_file(file, match_type="none"),
                blocking=False,
            )
        return _make_result(
            claim_id=claim_id,
            claim_type="method",
            claim_text=claim_text,
            classification="insufficient_evidence",
            reason=(
                f"Method '{name}' was not found, but file analysis for "
                f"'{path}' has status '{status}'. Absence cannot be verified "
                "while indexing or parsing is incomplete or unsupported."
            ),
            evidence=_evidence_for_file(file, match_type="none"),
            blocking=presumed_present,
        )
    if presumed_present:
        if _python_analysis_complete(repository_id):
            return _make_result(
                claim_id=claim_id,
                claim_type="method",
                claim_text=claim_text,
                classification="contradicted",
                reason=(
                    f"Method '{name}' was not found in any parsed Python file; "
                    "all Python files in the repository have completed analysis."
                ),
                evidence=[],
            )
        return _make_result(
            claim_id=claim_id,
            claim_type="method",
            claim_text=claim_text,
            classification="insufficient_evidence",
            reason=(
                f"Method '{name}' was not found in the global symbol index, and "
                "not all Python files have completed analysis. Verified absence "
                "cannot be distinguished from incomplete indexing."
            ),
            evidence=[],
        )
    return _make_result(
        claim_id=claim_id,
        claim_type="method",
        claim_text=claim_text,
        classification="insufficient_evidence",
        reason=(
            f"Method '{name}' was not found in the global symbol index; "
            "it may be external or imported, so this is not treated as a "
            "repository contradiction."
        ),
        evidence=[],
        blocking=False,
    )


def _resolve_module_file(
    file_lookup: dict[str, RepositoryFile],
    module: str,
) -> str | None:
    normalized = module.strip()
    dotted = normalized.replace(".", "/")
    candidates = [
        path
        for path in file_lookup
        if path in {f"{normalized}.py", f"{dotted}.py", f"{normalized}/__init__.py", f"{dotted}/__init__.py"}
        or path.endswith(f"/{normalized}.py")
        or path.endswith(f"/{dotted}.py")
        or path.endswith(f"/{normalized}/__init__.py")
        or path.endswith(f"/{dotted}/__init__.py")
    ]
    if len(candidates) == 1:
        return candidates[0]
    return None


def _verify_import(
    repository_id: str,
    repository_path: Path,
    file_lookup: dict[str, RepositoryFile],
    claim_id: str,
    claim_text: str,
    claim: dict[str, object],
) -> VerificationResult:
    module = str(claim.get("module") or claim_text).strip()
    name = claim.get("name")
    if name:
        name = str(name).strip()
        module_file = _resolve_module_file(file_lookup, module)
        if module_file is None:
            return _make_result(
                claim_id=claim_id,
                claim_type="import",
                claim_text=claim_text,
                classification="insufficient_evidence",
                reason=(
                    f"Import module '{module}' was not found in the indexed "
                    "repository. It may be an external dependency, so absence "
                    "cannot be treated as a repository contradiction."
                ),
                evidence=[],
                blocking=False,
            )
        status, _ = _analysis_status(repository_id, module_file)
        if status != "parsed":
            return _make_result(
                claim_id=claim_id,
                claim_type="import",
                claim_text=claim_text,
                classification="insufficient_evidence",
                reason=(
                    f"Import module '{module}' maps to '{module_file}', but "
                    f"its analysis status is '{status}'; imported-name absence "
                    "cannot be verified while parsing is incomplete."
                ),
                evidence=_evidence_for_file(file_lookup[module_file], match_type="none"),
            )
        symbols = _symbol_exists(repository_id, module_file, name, kind=None)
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
                claim_type="import",
                claim_text=claim_text,
                classification="supported",
                reason=(
                    f"Import '{module}' exposes '{name}' in the indexed module."
                ),
                evidence=evidence,
            )
        if not symbols and name:
            try:
                content = read_file_content(repository_path, file_lookup[module_file])
            except Exception:
                content = None
            if content is not None:
                name_pattern = re.compile(rf"\b{re.escape(str(name))}\b")
                for line in content.content.splitlines():
                    stripped = line.strip()
                    if stripped.startswith("#") or "import" not in stripped:
                        continue
                    if name_pattern.search(stripped):
                        return _make_result(
                            claim_id=claim_id,
                            claim_type="import",
                            claim_text=claim_text,
                            classification="supported",
                            reason=(
                                f"Parsed module '{module_file}' imports or aliases "
                                f"'{name}' (re-export or dependency binding)."
                            ),
                            evidence=_evidence_for_file(
                                file_lookup[module_file], match_type="import_alias"
                            ),
                        )
        return _make_result(
            claim_id=claim_id,
            claim_type="import",
            claim_text=claim_text,
            classification="contradicted",
            reason=(
                f"Parsed module '{module_file}' does not declare imported "
                f"name '{name}'."
            ),
            evidence=_evidence_for_file(file_lookup[module_file], match_type="none"),
        )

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
        classification="insufficient_evidence",
        reason=(
            f"Import '{module}' does not resolve within the indexed repository. "
            "It may be an external dependency, so it is not treated as a "
            "repository contradiction."
        ),
        evidence=[],
        blocking=False,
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
    path_value = claim.get("path")
    path = str(path_value).strip() if path_value else None
    snippet = str(claim.get("snippet") or "").strip()
    file = file_lookup.get(path) if path else None
    if not path:
        return _make_result(
            claim_id=claim_id,
            claim_type="snippet",
            claim_text=claim_text,
            classification="insufficient_evidence",
            reason=(
                "A quoted snippet was provided without a file path or a "
                "retrieved citation, so it cannot be checked against source."
            ),
            evidence=[],
        )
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


def _last_symbol_component(name: str) -> str:
    return name.strip().strip("`").split(".")[-1]


def _split_dotted_identifier(name: str) -> tuple[str, str | None]:
    cleaned = name.strip().strip("`")
    if "." in cleaned:
        parts = cleaned.split(".")
        return parts[-1], ".".join(parts[:-1])
    return cleaned, None


def _looks_like_path(token: str) -> bool:
    token = token.strip().strip("`")
    if "/" in token:
        return True
    return Path(token).suffix.lower() in CODE_PATH_EXTENSIONS


def _path_candidates(sentence: str) -> list[tuple[str, int, int]]:
    candidates: list[tuple[str, int, int]] = []
    seen: set[tuple[str, int, int]] = set()

    def add(path: str, start: int, end: int) -> None:
        key = (path, start, end)
        if key not in seen:
            seen.add(key)
            candidates.append(key)

    for match in BARE_PATH_PATTERN.finditer(sentence):
        add(match.group(0), match.start(), match.end())
    for match in BACKTICK_PATTERN.finditer(sentence):
        token = match.group(1).strip()
        if _looks_like_path(token):
            add(token, match.start(), match.end())
    for match in CITATION_PATTERN.finditer(sentence):
        add(match.group(1), match.start(), match.end())
    return candidates


def _nearest_path(
    candidates: list[tuple[str, int, int]],
    position: int,
) -> str | None:
    before = [candidate for candidate in candidates if candidate[2] <= position]
    if before:
        return before[-1][0]
    after = [candidate for candidate in candidates if candidate[1] >= position]
    if after:
        return after[0][0]
    return None


NEGATION_PHRASES = (
    "does not exist",
    "do not exist",
    "did not exist",
    "not exist",
    "no such",
    "cannot be found",
    "can't be found",
    "not found",
    "is missing",
    "are missing",
    "does not define",
    "does not export",
    "not defined",
    "absent",
)


def _is_negated(sentence: str, start: int, end: int) -> bool:
    window = sentence[max(0, start - 160):end + 160].lower()
    return any(phrase in window for phrase in NEGATION_PHRASES)


def extract_claims(
    answer: str,
    context_paths: list[str] | None = None,
    presumed_present: bool = False,
) -> list[dict[str, object]]:
    """Extract concrete file, symbol, line, snippet, and import claims.

    Backticked identifiers and identifiers introduced by function/method/class
    wording are treated as symbol claims. Paths and citations are extracted
    separately. Behavior-only prose is not extracted as a claim; it is reported
    through coverage metrics rather than being silently treated as verified.
    """
    claims: list[dict[str, object]] = []
    seen: set[tuple[object, ...]] = set()

    def add(claim: dict[str, object]) -> None:
        key = (
            claim.get("type"),
            str(claim.get("path") or ""),
            str(claim.get("name") or ""),
            str(claim.get("module") or ""),
            str(claim.get("start_line") or ""),
            str(claim.get("end_line") or ""),
            _normalize(str(claim.get("snippet") or ""))[:200],
        )
        if key in seen:
            return
        seen.add(key)
        claim["claim_id"] = f"extracted-{len(claims) + 1}"
        claim["presumed_present"] = presumed_present
        claims.append(claim)

    citation_paths = [match.group(1) for match in CITATION_PATTERN.finditer(answer)]
    context = list(context_paths or [])

    for match in FENCED_CODE_PATTERN.finditer(answer):
        snippet = match.group(1).strip()
        if not snippet:
            continue
        before = answer[max(0, match.start() - 500):match.start()]
        path = None
        for candidate in reversed(list(BARE_PATH_PATTERN.finditer(before))):
            path = candidate.group(0)
            break
        if path is None:
            for match_in_backticks in reversed(list(BACKTICK_PATTERN.finditer(before))):
                token = match_in_backticks.group(1).strip()
                if _looks_like_path(token):
                    path = token
                    break
        if path is None and citation_paths:
            path = citation_paths[-1]
        if path is None and len(context) == 1:
            path = context[0]
        add({
            "type": "snippet",
            "text": snippet[:1000],
            "path": path,
            "snippet": snippet,
        })

    for sentence in SENTENCE_PATTERN.split(answer):
        sentence = sentence.strip()
        if not sentence:
            continue
        candidates = _path_candidates(sentence)
        cited_paths = {
            match.group(1) for match in CITATION_PATTERN.finditer(sentence)
        }
        for path, _start, _end in candidates:
            if path in cited_paths:
                continue
            add({"type": "file_path", "text": path, "path": path})
        for match in CITATION_PATTERN.finditer(sentence):
            path = match.group(1)
            line = int(match.group(2))
            add({
                "type": "line_range",
                "text": match.group(0),
                "path": path,
                "start_line": line,
                "end_line": line,
            })
        for match in SYMBOL_AFTER_KIND_PATTERN.finditer(sentence):
            if _is_negated(sentence, match.start(), match.end()):
                continue
            raw = match.group(1)
            if raw.lower() in COMMON_TERMS:
                continue
            name, module = _split_dotted_identifier(raw)
            path = _nearest_path(candidates, match.start())
            if path is None and len(context) == 1:
                path = context[0]
            add({
                "type": "symbol",
                "text": sentence[:500],
                "name": name,
                "module": module,
                "path": path,
            })
        for match in SYMBOL_BEFORE_KIND_PATTERN.finditer(sentence):
            if _is_negated(sentence, match.start(), match.end()):
                continue
            raw = match.group(1)
            if raw.lower() in COMMON_TERMS:
                continue
            if "_" not in raw and not (
                any(char.isupper() for char in raw)
                and any(char.islower() for char in raw)
            ):
                continue
            name, module = _split_dotted_identifier(raw)
            path = _nearest_path(candidates, match.start())
            if path is None and len(context) == 1:
                path = context[0]
            add({
                "type": "symbol",
                "text": sentence[:500],
                "name": name,
                "module": module,
                "path": path,
            })
        for match in BACKTICK_IDENTIFIER_PATTERN.finditer(sentence):
            token = match.group(1)
            lowered = token.lower()
            if lowered in COMMON_TERMS or _looks_like_path(token):
                continue
            if _is_negated(sentence, match.start(), match.end()):
                continue
            has_kind_or_path = bool(
                SYMBOL_AFTER_KIND_PATTERN.search(sentence)
                or candidates
            )
            has_identifier_shape = (
                "_" in token
                or (
                    any(char.isupper() for char in token)
                    and any(char.islower() for char in token)
                )
            )
            if not (has_kind_or_path or has_identifier_shape):
                continue
            name, module = _split_dotted_identifier(token)
            path = _nearest_path(candidates, match.start())
            if path is None and len(context) == 1:
                path = context[0]
            add({
                "type": "symbol",
                "text": sentence[:500],
                "name": name,
                "module": module,
                "path": path,
            })
        for match in IMPORT_PATTERN.finditer(sentence):
            if match.group(1):
                module = match.group(1)
                names = [
                    name.strip()
                    for name in match.group(2).split(",")
                    if name.strip()
                ]
            else:
                module = match.group(3)
                names = []
            for name in (names[:1] if names else [None]):
                add({
                    "type": "import",
                    "text": sentence[:500],
                    "module": module,
                    "name": name,
                })
    return claims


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
    context_paths: list[str] | None = None,
) -> ClaimVerificationReport:
    """Verify an LLM answer: explicit structured claims plus extracted claims.

    Citations, file paths, symbols, imports, and quoted snippets are extracted
    from the answer. Behavioral-only prose is not treated as a verified claim.
    """
    claims: list[dict[str, object]] = list(structured_claims or [])
    claims.extend(extract_claims(answer, context_paths, presumed_present=False))
    deduped: list[dict[str, object]] = []
    seen: set[tuple[object, ...]] = set()
    for claim in claims:
        key = (
            claim.get("type"),
            str(claim.get("path") or ""),
            str(claim.get("name") or ""),
            str(claim.get("module") or ""),
            str(claim.get("start_line") or ""),
            str(claim.get("end_line") or ""),
            _normalize(str(claim.get("snippet") or ""))[:200],
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(claim)
    return verify_claims(
        repository_id=repository_id,
        repository_path=repository_path,
        indexed_files=indexed_files,
        claims=deduped,
    )
