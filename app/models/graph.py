"""API models for the repository intelligence graph."""

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class GraphNodeType(str, Enum):
    FILE = "file"
    FUNCTION = "function"
    CLASS = "class"
    METHOD = "method"
    IMPORT = "import"
    UNKNOWN = "unknown"


class GraphEdgeType(str, Enum):
    CONTAINS = "contains"
    IMPORTS = "imports"
    CALLS = "calls"
    TESTS = "tests"


class GraphNode(BaseModel):
    id: str
    label: str
    type: GraphNodeType
    path: str | None = None
    start_line: int | None = Field(default=None, ge=1)
    end_line: int | None = Field(default=None, ge=1)
    signature: str | None = None
    cluster: str | None = None
    resolved: bool = True
    object_id: str | None = None


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    type: GraphEdgeType
    resolved: bool = True


class GraphStats(BaseModel):
    node_count: int
    edge_count: int
    file_count: int
    symbol_count: int
    resolved_edge_count: int
    unresolved_edge_count: int
    build_ms: float


class GraphData(BaseModel):
    repository_id: str
    object_id: str | None
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    stats: GraphStats
    head_commit: str | None = None
    cache_source: Literal["build", "cache"] = "build"
