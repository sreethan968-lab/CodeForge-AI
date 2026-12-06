"""Database integrity tests."""

import sqlite3

import pytest

from app.core import database


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        tmp_path / "test.db",
    )

    database.initialize_database()


@pytest.mark.parametrize(
    "duplicate_url",
    [
        "https://github.com/developer/example",
        "https://github.com/Developer/Example",
    ],
)
def test_repository_url_uniqueness(duplicate_url):
    statement = """
        INSERT INTO repositories (
            id, name, owner, url, branch
        )
        VALUES (?, ?, ?, ?, ?)
    """

    with database.get_connection() as connection:
        connection.execute(
            statement,
            (
                "repo-one",
                "example",
                "developer",
                "https://github.com/developer/example",
                "main",
            ),
        )

    with pytest.raises(sqlite3.IntegrityError):
        with database.get_connection() as connection:
            connection.execute(
                statement,
                (
                    "repo-two",
                    "example",
                    "developer",
                    duplicate_url,
                    "main",
                ),
            )

    with database.get_connection() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM repositories"
        ).fetchone()[0]

    assert count == 1
