"""Read-only repository workflow plan models."""

from typing import Literal

from pydantic import BaseModel, Field

from app.models.search import SearchResult


WorkflowKind = Literal["debug", "refactor", "test"]


class WorkflowRequest(BaseModel):
    kind: WorkflowKind
    query: str = Field(min_length=2, max_length=1000)


class WorkflowStep(BaseModel):
    title: str
    description: str


class WorkflowPlan(BaseModel):
    repository_id: str
    kind: WorkflowKind
    summary: str
    steps: list[WorkflowStep]
    evidence: list[SearchResult]
