"""API models for parsed repository structure."""

from typing import Literal

from pydantic import BaseModel, Field


SymbolKind = Literal["function", "class", "method", "import"]
AnalysisStatus = Literal[
    "not_indexed",
    "parsed",
    "error",
    "unsupported",
    "skipped",
    "stale",
]


class CodeSymbol(BaseModel):
    symbol_id: int | None = None
    repository_id: str
    path: str
    object_id: str
    language: str
    name: str
    kind: SymbolKind
    signature: str
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    parent_name: str | None = None


class FileStructure(BaseModel):
    repository_id: str
    path: str
    object_id: str
    language: str
    status: AnalysisStatus
    error: str | None = None
    can_index: bool
    symbols: list[CodeSymbol] = Field(default_factory=list)


class StructureIndexSummary(BaseModel):
    repository_id: str
    indexed_files: int
    parsed_files: int
    error_files: int
    unsupported_files: int
    skipped_files: int
