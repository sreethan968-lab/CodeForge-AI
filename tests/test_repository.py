"""Tests for repository intelligence."""

import pytest

from app.services.repository_service import (
    validate_repository_file_count,
    validate_repository_url,
)
from app.services.language_detector import detect_language


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/example/project",
        "https://github.com/example/project.git",
        "https://github.com/example/project/",
    ],
)
def test_valid_repository_url(url):
    assert validate_repository_url(url) == ("example", "project")


@pytest.mark.parametrize(
    "url",
    [
        "",
        "https://google.com",
        "http://github.com/example/project",
        "https://github.com.evil.com/example/project",
        "C:/Users/example/project",
        "https://github.com/example/..",
        "https://github.com/example/project/issues",
    ],
)
def test_invalid_repository_url(url):
    with pytest.raises(ValueError):
        validate_repository_url(url)


@pytest.mark.parametrize(
    "filename,expected",
    [
        ("main.py", "Python"),
        ("App.tsx", "TypeScript"),
        ("PlayerController.cs", "C#"),
        ("main.cpp", "C++"),
        ("index.html", "HTML"),
        ("style.css", "CSS"),
        ("unknown.xyz", "Unknown"),
        ("SCRIPT.PY", "Python"),
    ],
)
def test_language_detection(filename, expected):
    assert detect_language(filename) == expected


def test_repository_file_count_limit_rejects_oversized_snapshot() -> None:
    with pytest.raises(ValueError, match="file import limit"):
        validate_repository_file_count(10_001)
