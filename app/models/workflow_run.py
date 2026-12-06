"""Persistent read-only workflow run and approval models."""

from typing import Literal

from pydantic import BaseModel, Field


WorkflowStatus = Literal[
    "pending_approval",
    "approved",
    "rejected",
    "cancelled",
]


class WorkflowRunRequest(BaseModel):
    kind: Literal["debug", "refactor", "test"]
    summary: str = Field(min_length=2, max_length=1000)
    details: str | None = Field(default=None, max_length=20000)


class WorkflowDecision(BaseModel):
    decision: Literal["approve", "reject"]


class WorkflowRun(BaseModel):
    run_id: str
    repository_id: str
    kind: Literal["debug", "refactor", "test"]
    status: WorkflowStatus
    summary: str
    details: str | None = None
    created_at: str
