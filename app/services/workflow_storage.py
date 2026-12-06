"""Persistent workflow run and approval storage."""

from uuid import uuid4

from app.core.database import get_connection
from app.models.workflow_run import (
    WorkflowRun,
    WorkflowRunRequest,
)


def create_workflow_run(
    repository_id: str,
    request: WorkflowRunRequest,
) -> WorkflowRun:
    run_id = uuid4().hex
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO repository_workflow_runs (
                run_id, repository_id, kind, status, summary, details
            )
            VALUES (?, ?, ?, 'pending_approval', ?, ?)
            """,
            (
                run_id,
                repository_id,
                request.kind,
                request.summary,
                request.details,
            ),
        )
        row = connection.execute(
            """
            SELECT run_id, repository_id, kind, status, summary, details, created_at
            FROM repository_workflow_runs
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchone()
    return WorkflowRun(**dict(row))


def decide_workflow_run(
    run_id: str,
    decision: str,
) -> WorkflowRun | None:
    status = "approved" if decision == "approve" else "rejected"
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE repository_workflow_runs
            SET status = ?
            WHERE run_id = ? AND status = 'pending_approval'
            """,
            (status, run_id),
        )
        row = connection.execute(
            """
            SELECT run_id, repository_id, kind, status, summary, details, created_at
            FROM repository_workflow_runs
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchone()
    return WorkflowRun(**dict(row)) if row is not None else None


def list_workflow_runs(repository_id: str) -> list[WorkflowRun]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT run_id, repository_id, kind, status, summary, details, created_at
            FROM repository_workflow_runs
            WHERE repository_id = ?
            ORDER BY created_at DESC, run_id DESC
            """,
            (repository_id,),
        ).fetchall()
    return [WorkflowRun(**dict(row)) for row in rows]
