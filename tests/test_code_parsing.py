"""Tests for registered Tree-sitter language adapters."""

import pytest

from app.services.code_parsing.registry import parser_registry


def test_python_extracts_imports_nested_functions_and_methods() -> None:
    source = (
        "from collections import Counter\n"
        "class CounterStore:\n"
        "    def update(self, value: int) -> None:\n"
        "        def normalize(item: int) -> int:\n"
        "            return item\n"
        "        normalize(value)\n"
        "def make_store(name: str):\n"
        "    return CounterStore()\n"
    ).encode()

    result = parser_registry.parse("Python", source, "store.py")

    assert result.status == "parsed"
    assert result.error is None
    assert [(symbol.kind, symbol.name) for symbol in result.symbols] == [
        ("import", "from collections import Counter"),
        ("class", "CounterStore"),
        ("method", "update"),
        ("function", "normalize"),
        ("function", "make_store"),
    ]
    method = next(item for item in result.symbols if item.name == "update")
    nested = next(
        item for item in result.symbols if item.name == "normalize"
    )
    assert method.signature.startswith("def update(self, value: int)")
    assert (method.start_line, method.end_line) == (3, 6)
    assert nested.parent_name == "update"


@pytest.mark.parametrize(
    ("language", "path", "source"),
    [
        (
            "JavaScript",
            "component.js",
            b"import x from 'pkg';\n"
            b"class Store { update(value) { return value; } }\n"
            b"function create() { return new Store(); }\n"
            b"const normalize = (value) => value;\n",
        ),
        (
            "TypeScript",
            "component.ts",
            b"import type { Item } from './item';\n"
            b"class Store { update(value: Item): Item { return value; } }\n"
            b"function create(value: Item): Item { return value; }\n"
            b"const normalize = (value: Item): Item => value;\n",
        ),
        (
            "TypeScript",
            "component.tsx",
            b"export const View = () => <main />;\n",
        ),
    ],
)
def test_javascript_and_typescript_symbols(
    language: str,
    path: str,
    source: bytes,
) -> None:
    result = parser_registry.parse(language, source, path)

    assert result.status == "parsed"
    assert result.error is None
    assert any(symbol.kind == "function" for symbol in result.symbols)
    if path != "component.tsx":
        assert any(symbol.kind == "import" for symbol in result.symbols)
        assert any(symbol.kind == "class" for symbol in result.symbols)
        assert any(symbol.kind == "method" for symbol in result.symbols)
        assert any(symbol.name == "normalize" for symbol in result.symbols)
    else:
        assert result.symbols[0].name == "View"


def test_empty_source_is_valid_with_no_symbols() -> None:
    result = parser_registry.parse("Python", b"", "empty.py")

    assert result.status == "parsed"
    assert result.symbols == ()


def test_malformed_source_reports_parse_error() -> None:
    result = parser_registry.parse(
        "Python",
        b"def broken(:\n    pass\n",
        "broken.py",
    )

    assert result.status == "error"
    assert result.error is not None
    assert result.error.startswith("Syntax parsing found")


def test_unsupported_language_is_explicit() -> None:
    result = parser_registry.parse(
        "Unknown",
        b"not parsed",
        "data.xyz",
    )

    assert result.status == "unsupported"
    assert result.symbols == ()
    assert result.error == "No parser is registered for Unknown."
