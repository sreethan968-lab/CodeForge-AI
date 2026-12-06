"""Scanner and indexer must accept the same Git tree entries."""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.models.repository_file import RepositoryFile
from app.services.file_indexer import index_repository
from app.services.file_scanner import scan_repository


OBJECT_ID = b"a" * 40


def tree_entry(
    mode: bytes,
    object_type: bytes,
    path: bytes,
    size: bytes = b"10",
) -> bytes:
    return (
        mode
        + b" "
        + object_type
        + b" "
        + OBJECT_ID
        + b" "
        + size
        + b"\t"
        + path
        + b"\x00"
    )


def scan_and_index(
    monkeypatch: pytest.MonkeyPatch,
    output: bytes,
) -> tuple[dict[str, object], list[RepositoryFile]]:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(stdout=output),
    )

    scan = scan_repository(Path("unused-repository"))
    files = index_repository("a" * 32, Path("unused-repository"))
    return scan, files


def test_scanner_and_indexer_share_filename_eligibility(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = b"".join(
        [
            tree_entry(b"100644", b"blob", b"main.py"),
            tree_entry(b"100644", b"blob", "src/caf\u00e9.py".encode()),
            tree_entry(
                b"100644",
                b"blob",
                "src/\ufffd.py".encode(),
            ),
            tree_entry(b"100644", b"blob", b"src/\xff.py"),
            tree_entry(b"120000", b"blob", b"symlink.py"),
            tree_entry(
                b"160000",
                b"commit",
                b"submodule",
                size=b"-",
            ),
            tree_entry(b"100644", b"blob", b"../outside.py"),
            tree_entry(b"100644", b"blob", b"/absolute.py"),
            tree_entry(b"100644", b"blob", b"folder\\unsafe.py"),
        ]
    )

    scan, files = scan_and_index(monkeypatch, output)

    expected_paths = [
        "main.py",
        "src/caf\u00e9.py",
        "src/\ufffd.py",
    ]
    assert scan["files"] == expected_paths
    assert scan["total_files"] == len(files) == len(expected_paths)
    assert scan["languages"] == {"Python": len(expected_paths)}
    assert [file.path for file in files] == expected_paths
    assert len({file.path for file in files}) == len(files)


@pytest.mark.parametrize(
    "output",
    [
        b"",
        tree_entry(b"100644", b"blob", b"invalid-\xff.py"),
        tree_entry(b"120000", b"blob", b"only-symlink.py"),
        tree_entry(
            b"160000",
            b"commit",
            b"only-submodule",
            size=b"-",
        ),
        tree_entry(b"100644", b"blob", b"../unsafe.py"),
    ],
)
def test_empty_or_ineligible_tree_has_no_files(
    monkeypatch: pytest.MonkeyPatch,
    output: bytes,
) -> None:
    scan, files = scan_and_index(monkeypatch, output)

    assert scan == {
        "total_files": 0,
        "languages": {},
        "files": [],
    }
    assert files == []
