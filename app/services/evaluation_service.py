"""Read-only workspace indexing and workflow coverage summary."""

from app.core.database import get_connection
from app.models.evaluation import EvaluationSummary


def get_evaluation_summary() -> EvaluationSummary:
    with get_connection() as connection:
        repositories = connection.execute(
            "SELECT COUNT(*) FROM repositories"
        ).fetchone()[0]
        indexed_files = connection.execute(
            "SELECT COUNT(*) FROM repository_files"
        ).fetchone()[0]
        readable = connection.execute(
            """
            SELECT COUNT(*)
            FROM repository_files
            WHERE is_readable = 1
            """
        ).fetchone()[0]
        analyzed_files = connection.execute(
            "SELECT COUNT(*) FROM repository_file_analysis"
        ).fetchone()[0]
        symbols = connection.execute(
            "SELECT COUNT(*) FROM repository_symbols"
        ).fetchone()[0]
        search_documents = connection.execute(
            "SELECT COUNT(*) FROM repository_search_documents"
        ).fetchone()[0]
        workflow_runs = connection.execute(
            "SELECT COUNT(*) FROM repository_workflow_runs"
        ).fetchone()[0]

    return EvaluationSummary(
        repositories=repositories,
        indexed_files=indexed_files,
        readable_files=readable,
        analyzed_files=analyzed_files,
        symbols=symbols,
        search_documents=search_documents,
        workflow_runs=workflow_runs,
    )
