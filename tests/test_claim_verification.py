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
    assert result.classification == "contradicted"
    assert "not found" in result.reason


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
    report = claim_verification.verify_claims(
        "r" * 32,
        Path("."),
        [file],
        [
            {
                "claim_id": "c1",
                "type": "import",
                "text": "nonexistent.module",
                "module": "nonexistent.module",
            }
        ],
    )
    result = report.results[0]
    assert result.classification == "contradicted"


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
