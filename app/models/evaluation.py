"""Local workspace evaluation summary models."""

from pydantic import BaseModel


class EvaluationSummary(BaseModel):
    repositories: int
    indexed_files: int
    readable_files: int
    analyzed_files: int
    symbols: int
    search_documents: int
    workflow_runs: int
