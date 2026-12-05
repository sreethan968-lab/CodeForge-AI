"""Python Tree-sitter adapter."""

from tree_sitter import Language, Node, Parser
import tree_sitter_python

from app.services.code_parsing.models import ParseResult, ParsedSymbol
from app.services.code_parsing.tree_sitter_utils import (
    node_signature,
    node_text,
    parse_result,
)


class PythonParser:
    def __init__(self) -> None:
        self._language = Language(tree_sitter_python.language())

    def parse(self, source: bytes, path: str) -> ParseResult:
        parser = Parser(self._language)
        root = parser.parse(source).root_node
        symbols: list[ParsedSymbol] = []

        def visit(
            node: Node,
            parent_name: str | None = None,
            in_class: bool = False,
        ) -> None:
            if node.type in {"import_statement", "import_from_statement"}:
                statement = node_text(source, node).strip()
                symbols.append(
                    ParsedSymbol(
                        name=statement,
                        kind="import",
                        signature=statement,
                        start_line=node.start_point.row + 1,
                        end_line=node.end_point.row + 1,
                        parent_name=parent_name,
                    )
                )
                return

            if node.type == "class_definition":
                name_node = node.child_by_field_name("name")
                if name_node is not None:
                    name = node_text(source, name_node)
                    symbols.append(
                        ParsedSymbol(
                            name=name,
                            kind="class",
                            signature=node_signature(source, node),
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            parent_name=parent_name,
                        )
                    )
                    for child in node.named_children:
                        visit(child, name, True)
                    return

            if node.type == "function_definition":
                name_node = node.child_by_field_name("name")
                if name_node is not None:
                    name = node_text(source, name_node)
                    symbols.append(
                        ParsedSymbol(
                            name=name,
                            kind="method" if in_class else "function",
                            signature=node_signature(source, node),
                            start_line=node.start_point.row + 1,
                            end_line=node.end_point.row + 1,
                            parent_name=parent_name,
                        )
                    )
                    for child in node.named_children:
                        visit(child, name, False)
                    return

            for child in node.named_children:
                visit(child, parent_name, in_class)

        visit(root)
        return parse_result(root, symbols)
