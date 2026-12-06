"""Persisted review drafts survive workflow approval decisions."""

from app.core import database
from app.models.repository import RepositoryMetadata
from app.models.workflow_run import WorkflowRunRequest
from app.services.repository_storage import save_repository
from app.services.workflow_storage import (
    create_workflow_run,
    decide_workflow_run,
    list_workflow_runs,
)


def test_workflow_draft_is_kept_with_approval_record(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.db")
    database.initialize_database()
    repository_id = "a" * 32
    save_repository(
        RepositoryMetadata(
            id=repository_id,
            name="sample",
            owner="developer",
            url="https://github.com/developer/sample",
            branch="main",
            total_files=1,
        )
    )

    created = create_workflow_run(
        repository_id,
        WorkflowRunRequest(
            kind="refactor",
            summary="Review a proposed refactor",
            details="--- a/src/main.py\n+++ b/src/main.py\n",
        ),
    )
    decided = decide_workflow_run(created.run_id, "approve")
    listed = list_workflow_runs(repository_id)

    assert decided is not None
    assert decided.status == "approved"
    assert decided.details == created.details
    assert listed[0].details == created.details


def test_database_migrates_workflow_details_additively(
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "legacy.db")
    database.initialize_database()
    with database.get_connection() as connection:
        connection.execute(
            "ALTER TABLE repository_workflow_runs DROP COLUMN details"
        )

    database.initialize_database()

    with database.get_connection() as connection:
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(repository_workflow_runs)"
            ).fetchall()
        }
    assert "details" in columns
