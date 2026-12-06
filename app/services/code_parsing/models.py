"""Typed parser results shared by language adapters."""

from dataclasses import dataclass
from typing import Literal, Protocol


SymbolKind = Literal["function", "class", "method", "import"]
ParseStatus = Literal["parsed", "error", "unsupported"]


@dataclass(frozen=True)
class ParsedSymbol:
    name: str
    kind: SymbolKind
    signature: str
    start_line: int
    end_line: int
    parent_name: str | None = None


@dataclass(frozen=True)
class ParseResult:
    status: ParseStatus
    symbols: tuple[ParsedSymbol, ...] = ()
    error: str | None = None


class ParserAdapter(Protocol):
    def parse(self, source: bytes, path: str) -> ParseResult:
        ...
