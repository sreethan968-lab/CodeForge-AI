"""Create read-only repository workflow plans from grounded search matches."""

from pathlib import Path

from app.models.workflow import (
    WorkflowPlan,
    WorkflowRequest,
    WorkflowStep,
)
from app.models.repository_file import RepositoryFile
from app.services.search_indexer import search_repository


def create_workflow_plan(
    repository_id: str,
    repository_path: Path,
    indexed_files: list[RepositoryFile],
    request: WorkflowRequest,
) -> WorkflowPlan:
    evidence = search_repository(
        repository_id,
        repository_path,
        indexed_files,
        request.query,
        8,
    )

    if request.kind == "debug":
        title = "Repository debugging plan"
        steps = [
            WorkflowStep(
                title="Locate the failure boundary",
                description="Start at the strongest matched file and trace callers and inputs.",
            ),
            WorkflowStep(
                title="Reproduce locally",
                description="Use existing test commands and a minimal failing input; do not execute imported repository code automatically.",
            ),
            WorkflowStep(
                title="Inspect nearby symbols",
                description="Review matched functions, methods, and imports for state and control-flow assumptions.",
            ),
        ]
    elif request.kind == "refactor":
        title = "Repository refactoring plan"
        steps = [
            WorkflowStep(
                title="Define the bounded change",
                description="Keep the refactor to the matched symbol and explicitly preserve public behavior.",
            ),
            WorkflowStep(
                title="Check callers and dependencies",
                description="Review matched files and imports before changing signatures or shared state.",
            ),
            WorkflowStep(
                title="Apply and verify",
                description="Require human approval before edits and run the relevant existing tests afterward.",
            ),
        ]
    else:
        title = "Repository test-plan"
        steps = [
            WorkflowStep(
                title="Identify behavior boundaries",
                description="Use matched functions and classes to derive normal, invalid, and edge inputs.",
            ),
            WorkflowStep(
                title="Reuse existing test patterns",
                description="Place focused tests alongside existing suite conventions and avoid testing implementation constants.",
            ),
            WorkflowStep(
                title="Verify regressions",
                description="Run targeted tests first, then the complete suite before considering the change complete.",
            ),
        ]

    if evidence:
        summary = f"{title}. Found {len(evidence)} repository evidence match(es)."
    else:
        summary = (
            f"{title}. No indexed matches were found; build the search index "
            "and refine the query."
        )

    return WorkflowPlan(
        repository_id=repository_id,
        kind=request.kind,
        summary=summary,
        steps=steps,
        evidence=evidence,
    )
