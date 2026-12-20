"""Deterministic code-specific claim verification tests."""

from pathlib import Path

from app.models.repository_file import FileContent, RepositoryFile
from app.services import claim_verification


def _file(
    path: str,
    object_id: str = "a" * 40,
    language: str = "Python",
) -> RepositoryFile:
    return RepositoryFile(
        repository_id="r" * 32,
        path=path,
        name=path.rsplit("/", 1)[-1],
        extension=".py",
        language=language,
        size_bytes=100,
        object_id=object_id,
        is_binary=False,
        is_readable=True,
    )


def _make_source(lines: list[str]) -> FileContent:
    content = "\n".join(lines)
    return FileContent(
        path="src/example.py",
        language="Python",
        size_bytes=len(content),
        content=content,
        line_count=len(lines),
        encoding="utf-8",
    )


def test_supported_file_path_claim(monkeypatch):
    repository_id = "r" * 32
    file = _file("src/example.py")
    monkeypatch.setattr(claim_verification, "list_files", lambda *_: [file])
    report = claim_verification.verify_claims(
        repository_id,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "file_path",
                "text": "src/example.py",
                "path": "src/example.py",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "supported"
    assert "exists in the current indexed revision" in result.reason
    assert result.evidence[0].path == "src/example.py"


def test_contradicted_file_path_claim(monkeypatch):
    file = _file("src/example.py")
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "file_path",
                "text": "src/missing.py",
                "path": "src/missing.py",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "contradicted"
    assert "not present" in result.reason


def test_generic_basename_with_multiple_matches_is_ambiguous(monkeypatch):
    first = _file("pkg_a/__init__.py")
    second = _file("pkg_b/__init__.py")
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [first, second],
        [
            {
                "claim_id": "c1",
                "type": "file_path",
                "text": "__init__.py",
                "path": "__init__.py",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "insufficient_evidence"
    assert result.blocking is False
    assert "ambiguous" in result.reason


def test_generic_basename_with_single_match_is_supported(monkeypatch):
    only = _file("pkg/__init__.py")
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [only],
        [
            {
                "claim_id": "c1",
                "type": "file_path",
                "text": "__init__.py",
                "path": "__init__.py",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "supported"
    assert result.evidence[0].path == "pkg/__init__.py"


def test_import_reexport_is_supported(tmp_path, monkeypatch):
    from types import SimpleNamespace

    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "impl.py").write_text("class Thing:\n    pass\n", encoding="utf-8")
    (tmp_path / "pkg" / "__init__.py").write_text(
        "from .impl import Thing as Thing\n", encoding="utf-8"
    )
    monkeypatch.setattr(
        claim_verification.symbol_storage, "find_symbols", lambda **_: []
    )
    monkeypatch.setattr(
        claim_verification, "_analysis_status", lambda *_: ("parsed", None)
    )
    monkeypatch.setattr(
        claim_verification,
        "read_file_content",
        lambda repo, file: SimpleNamespace(
            content=(tmp_path / file.path).read_text(encoding="utf-8")
        ),
    )
    files = [_file("pkg/__init__.py"), _file("pkg/impl.py")]
    report = claim_verification.verify_claims(
        "r" * 32,
        tmp_path,
        files,
        [
            {
                "claim_id": "c1",
                "type": "import",
                "text": "from pkg import Thing",
                "module": "pkg",
                "name": "Thing",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "supported"
    assert "re-export" in result.reason or "imports or aliases" in result.reason


def test_supported_symbol_claim(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification.symbol_storage,
        "find_symbols",
        lambda **_: [
            type(
                "S",
                (),
                {
                    "path": "src/example.py",
                    "object_id": "b" * 40,
                    "start_line": 5,
                    "end_line": 8,
                    "signature": "def foo():",
                },
            )()
        ],
    )
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "symbol",
                "text": "foo",
                "name": "foo",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "supported"
    assert result.evidence[0].snippet == "def foo():"


def test_contradicted_symbol_claim(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification.symbol_storage,
        "find_symbols",
        lambda **_: [],
    )
    monkeypatch.setattr(
        claim_verification,
        "_analysis_status",
        lambda *_: ("parsed", None),
    )
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "symbol",
                "text": "nonexistent",
                "name": "nonexistent",
                "path": "src/example.py",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "contradicted"
    assert "not found in parsed file" in result.reason


def test_global_symbol_absence_is_insufficient_without_scope(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification.symbol_storage,
        "find_symbols",
        lambda **_: [],
    )
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "symbol",
                "text": "nonexistent",
                "name": "nonexistent",
                "presumed_present": False,
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "insufficient_evidence"
    assert "not treated as a repository contradiction" in result.reason


def test_global_symbol_absence_presumed_present_incomplete_is_insufficient(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification.symbol_storage,
        "find_symbols",
        lambda **_: [],
    )
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "symbol",
                "text": "nonexistent",
                "name": "nonexistent",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "insufficient_evidence"
    assert "cannot be distinguished from incomplete indexing" in result.reason


def test_symbol_absence_in_incomplete_file_is_insufficient(monkeypatch):
    file = _file("src/docs.md")
    monkeypatch.setattr(
        claim_verification.symbol_storage,
        "find_symbols",
        lambda **_: [],
    )
    monkeypatch.setattr(
        claim_verification,
        "_analysis_status",
        lambda *_: ("unsupported", None),
    )
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "symbol",
                "text": "nonexistent",
                "name": "nonexistent",
                "path": "src/docs.md",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "insufficient_evidence"
    assert "status 'unsupported'" in result.reason


def test_supported_method_claim(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification.symbol_storage,
        "find_symbols",
        lambda **_: [
            type(
                "S",
                (),
                {
                    "path": "src/example.py",
                    "object_id": "b" * 40,
                    "start_line": 5,
                    "end_line": 8,
                    "signature": "def process(self):",
                },
            )()
        ],
    )
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "method",
                "text": "process",
                "name": "process",
                "parent_name": "Handler",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "supported"
    assert result.evidence[0].match_type == "exact"


def test_supported_import_claim_via_file(monkeypatch):
    file = _file("src/example.py")
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "import",
                "text": "src.example",
                "module": "src.example",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "supported"


def test_contradicted_import_claim(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification.symbol_storage,
        "find_symbols",
        lambda **_: [],
    )
    monkeypatch.setattr(
        claim_verification,
        "_analysis_status",
        lambda *_: ("parsed", None),
    )
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "import",
                "text": "from src.example import missing",
                "module": "src.example",
                "name": "missing",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "contradicted"
    assert "does not declare imported name" in result.reason


def test_external_import_is_insufficient_evidence(monkeypatch):
    file = _file("src/example.py")
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "import",
                "text": "import nonexistent.module",
                "module": "nonexistent.module",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "insufficient_evidence"
    assert "external dependency" in result.reason


def test_supported_line_range_claim(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification,
        "read_file_content",
        lambda *_: _make_source(["line 1", "line 2", "line 3"]),
    )
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "line_range",
                "text": "src/example.py:2-3",
                "path": "src/example.py",
                "start_line": 2,
                "end_line": 3,
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "supported"
    assert result.evidence[0].snippet == "line 2\nline 3"


def test_contradicted_line_range_claim(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification,
        "read_file_content",
        lambda *_: _make_source(["line 1"]),
    )
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "line_range",
                "text": "src/example.py:5-6",
                "path": "src/example.py",
                "start_line": 5,
                "end_line": 6,
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "contradicted"


def test_supported_snippet_claim(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification,
        "read_file_content",
        lambda *_: _make_source(["def foo():", "    return 1"]),
    )
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "snippet",
                "text": "snippet",
                "path": "src/example.py",
                "snippet": "def foo():\n    return 1",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "supported"


def test_contradicted_snippet_claim(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification,
        "read_file_content",
        lambda *_: _make_source(["def bar():", "    return 2"]),
    )
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "snippet",
                "text": "snippet",
                "path": "src/example.py",
                "snippet": "def foo():\n    return 1",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "contradicted"


def test_supported_revision_claim(monkeypatch):
    file = _file("src/example.py", object_id="c" * 40)
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "revision",
                "text": "revision",
                "path": "src/example.py",
                "object_id": "c" * 40,
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "supported"


def test_contradicted_revision_claim(monkeypatch):
    file = _file("src/example.py", object_id="c" * 40)
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "revision",
                "text": "revision",
                "path": "src/example.py",
                "object_id": "d" * 40,
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "contradicted"


def test_extract_claims_finds_paths_symbols_and_citations():
    answer = (
        "In `src/example.py`, `APIRoute` is a class. "
        "`missing_helper` handles requests. See [src/example.py:1]."
    )
    claims = claim_verification.extract_claims(
        answer,
        context_paths=["src/example.py"],
    )
    symbols = {
        claim["name"]
        for claim in claims
        if claim["type"] == "symbol"
    }
    line_ranges = [
        claim for claim in claims if claim["type"] == "line_range"
    ]
    assert "APIRoute" in symbols
    assert "missing_helper" in symbols
    assert len(line_ranges) == 1
    assert line_ranges[0]["path"] == "src/example.py"
    assert line_ranges[0]["start_line"] == 1


def test_verify_answer_flags_fabricated_symbol(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification.symbol_storage,
        "find_symbols",
        lambda **_: [],
    )
    monkeypatch.setattr(
        claim_verification,
        "_analysis_status",
        lambda *_: ("parsed", None),
    )
    monkeypatch.setattr(
        claim_verification,
        "read_file_content",
        lambda *_: _make_source(["def real():", "    return 1"]),
    )
    answer = (
        "In `src/example.py`, `fabricated_helper` handles requests. "
        "See [src/example.py:1]."
    )
    report = claim_verification.verify_answer(
        "r" * 32,
        Path("."),
        [file],
        answer,
    )
    assert report.has_unsupported_claims is True
    fabricated = [
        result
        for result in report.results
        if result.claim_type == "symbol"
        and result.claim_text.find("fabricated_helper") != -1
    ]
    assert fabricated
    # Answer-extracted mentions are non-blocking when they cannot be scoped to
    # a repository definition (e.g. external base classes). Structured claims
    # with presumed presence are contradicted by test_contradicted_symbol_claim.
    assert fabricated[0].classification == "insufficient_evidence"
    assert fabricated[0].blocking is False


def test_verify_answer_allows_correct_nonexistent_statement(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification.symbol_storage,
        "find_symbols",
        lambda **_: [],
    )
    monkeypatch.setattr(
        claim_verification,
        "_analysis_status",
        lambda *_: ("parsed", None),
    )
    monkeypatch.setattr(
        claim_verification,
        "read_file_content",
        lambda *_: _make_source(["def real():", "    return 1"]),
    )
    answer = (
        "In `src/example.py`, `fabricated_helper` does not exist. "
        "See [src/example.py:1]."
    )
    report = claim_verification.verify_answer(
        "r" * 32,
        Path("."),
        [file],
        answer,
    )
    assert report.has_unsupported_claims is False
    assert not [
        result
        for result in report.results
        if result.claim_type == "symbol"
        and "fabricated_helper" in result.claim_text
    ]


def test_snippet_without_path_is_insufficient(monkeypatch):
    file = _file("src/example.py")
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "snippet",
                "text": "snippet",
                "snippet": "def foo():",
            }
        ],
    )
    assert report.results[0].classification == "insufficient_evidence"


def test_behavior_claim_is_insufficient_evidence(monkeypatch):
    file = _file("src/example.py")
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "behavior",
                "text": "foo always returns a positive integer",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "insufficient_evidence"
    assert "static source inspection" in result.reason


def test_extract_citations_from_answer():
    claims = claim_verification.extract_citations(
        "See [src/main.py:12] and [utils/helpers.py:5]."
    )
    assert claims == [
        {
            "claim_id": "citation-1",
            "type": "line_range",
            "text": "[src/main.py:12]",
            "path": "src/main.py",
            "start_line": 12,
            "end_line": 12,
        },
        {
            "claim_id": "citation-2",
            "type": "line_range",
            "text": "[utils/helpers.py:5]",
            "path": "utils/helpers.py",
            "start_line": 5,
            "end_line": 5,
        },
    ]


def test_verify_answer_reports_summary(monkeypatch):
    file = _file("src/example.py")
    monkeypatch.setattr(
        claim_verification.symbol_storage,
        "find_symbols",
        lambda **_: [],
    )
    monkeypatch.setattr(
        claim_verification,
        "read_file_content",
        lambda *_: _make_source(["line 1"]),
    )
    report = claim_verification.verify_answer(
        "r" * 32,
        Path("."),
        [file],
        "Uses [src/example.py:1] and [src/missing.py:99].",
    )
    assert len(report.results) == 2
    assert report.summary["supported"] == 1
    assert report.summary["contradicted"] == 1
    assert report.has_unsupported_claims is True
