"""Shared Tree-sitter source and syntax-error helpers."""

from tree_sitter import Node

from app.services.code_parsing.models import ParseResult, ParsedSymbol


def node_text(source: bytes, node: Node) -> str:
    return source[node.start_byte:node.end_byte].decode("utf-8")


def node_signature(source: bytes, node: Node) -> str:
    body = node.child_by_field_name("body")
    stop = body.start_byte if body is not None else node.end_byte
    return source[node.start_byte:stop].decode("utf-8").strip()


def syntax_error_count(root: Node) -> int:
    count = 0
    stack = [root]
    while stack:
        node = stack.pop()
        if node.is_error or node.is_missing:
            count += 1
        stack.extend(node.children)
    return count


def parse_result(
    root: Node,
    symbols: list[ParsedSymbol],
) -> ParseResult:
    if not root.has_error:
        return ParseResult(status="parsed", symbols=tuple(symbols))

    error_count = syntax_error_count(root)
    return ParseResult(
        status="error",
        symbols=tuple(symbols),
        error=(
            f"Syntax parsing found {error_count} error or missing node(s)."
        ),
    )
