"""Tests for repository indexing and source retrieval."""

import subprocess
from pathlib import Path

import pytest

from app.services.file_indexer import (
    index_repository,
    MAX_FILE_SIZE,
)
from app.services.file_reader import read_file_content
from app.services.file_scanner import scan_repository


@pytest.fixture
def sample_repository(tmp_path):
    repo = tmp_path / "sample"
    repo.mkdir()

    def git(*args):
        subprocess.run(
            ["git", *args],
            cwd=repo,
            check=True,
            capture_output=True,
        )

    git("init")
    git("config", "user.name", "CodeForge Test")
    git("config", "user.email", "test@example.com")

    (repo / "main.py").write_bytes(
        b"print('Hello CodeForge')\n"
    )

    (repo / "README.md").write_text(
        "# Sample repository",
        encoding="utf-8",
    )

    (repo / "image.png").write_bytes(
        b"\x89PNG\x00\x01"
    )

    (repo / "large.txt").write_bytes(
        b"a" * (MAX_FILE_SIZE + 1)
    )

    (repo / "binary.dat").write_bytes(
        b"hello\x00world"
    )

    (repo / "bom.py").write_bytes(
        b"\xef\xbb\xbfprint('Hello')\n"
    )

    git("add", ".")
    git("commit", "-m", "Create test files")

    return repo / ".git"


def test_file_count(sample_repository):
    files = index_repository(
        "test-repo", sample_repository
    )
    assert len(files) == 6


def test_scanner_metadata_matches_real_index(
    sample_repository: Path,
) -> None:
    scan = scan_repository(sample_repository)
    files = index_repository("test-repo", sample_repository)
    indexed_languages = {}

    for file in files:
        if file.language != "Unknown":
            indexed_languages[file.language] = (
                indexed_languages.get(file.language, 0) + 1
            )

    assert scan["total_files"] == len(files)
    assert scan["files"] == [file.path for file in files]
    assert scan["languages"] == indexed_languages


def test_language_detection(sample_repository):
    files = index_repository(
        "test-repo", sample_repository
    )
    file = next(f for f in files if f.path == "main.py")
    assert file.language == "Python"


def test_source_retrieval(sample_repository):
    files = index_repository(
        "test-repo", sample_repository
    )
    file = next(f for f in files if f.path == "main.py")

    result = read_file_content(sample_repository, file)

    assert "Hello CodeForge" in result.content
    assert result.line_count == 1


def test_binary_file_rejected(sample_repository):
    files = index_repository(
        "test-repo", sample_repository
    )
    file = next(f for f in files if f.path == "image.png")

    assert file.is_binary is True
    assert file.is_readable is False

    with pytest.raises(ValueError):
        read_file_content(sample_repository, file)


def test_oversized_file_rejected(sample_repository):
    files = index_repository(
        "test-repo", sample_repository
    )
    file = next(f for f in files if f.path == "large.txt")

    assert file.is_readable is False

    with pytest.raises(ValueError):
        read_file_content(sample_repository, file)


def test_hidden_binary_content_rejected(sample_repository):
    files = index_repository(
        "test-repo", sample_repository
    )
    file = next(f for f in files if f.path == "binary.dat")

    with pytest.raises(ValueError):
        read_file_content(sample_repository, file)


def test_utf8_bom_removed(sample_repository):
    files = index_repository(
        "test-repo", sample_repository
    )
    file = next(f for f in files if f.path == "bom.py")

    result = read_file_content(sample_repository, file)

    assert not result.content.startswith("\ufeff")
    assert result.content == "print('Hello')\n"
