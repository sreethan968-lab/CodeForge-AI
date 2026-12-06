"""JavaScript Tree-sitter adapter."""

from tree_sitter import Language, Node, Parser
import tree_sitter_javascript

from app.services.code_parsing.models import ParseResult, ParsedSymbol
from app.services.code_parsing.tree_sitter_utils import (
    node_signature,
    node_text,
    parse_result,
)


CLASS_NODES = {"class_declaration", "class_expression"}
FUNCTION_NODES = {
    "function_declaration",
    "generator_function_declaration",
}
METHOD_NODES = {
    "method_definition",
    "method_signature",
    "abstract_method_signature",
}


class JavaScriptParser:
    def __init__(self) -> None:
        self._language = Language(tree_sitter_javascript.language())

    def parse(self, source: bytes, path: str) -> ParseResult:
        parser = Parser(self._language)
        root = parser.parse(source).root_node
        return self._extract_tree(source, root)

    def _extract_tree(self, source: bytes, root: Node) -> ParseResult:
        symbols: list[ParsedSymbol] = []

        def add_symbol(
            node: Node,
            name_node: Node | None,
            kind: str,
            parent_name: str | None,
            signature_node: Node | None = None,
        ) -> str | None:
            if name_node is None:
                return None

            name = node_text(source, name_node)
            symbols.append(
                ParsedSymbol(
                    name=name,
                    kind=kind,
                    signature=node_signature(
                        source,
                        signature_node
                        if signature_node is not None
                        else node,
                    ),
                    start_line=node.start_point.row + 1,
                    end_line=node.end_point.row + 1,
                    parent_name=parent_name,
                )
            )
            return name

        def visit(
            node: Node,
            parent_name: str | None = None,
            in_class: bool = False,
        ) -> None:
            if node.type == "import_statement":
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

            if node.type in CLASS_NODES:
                name = add_symbol(
                    node,
                    node.child_by_field_name("name"),
                    "class",
                    parent_name,
                )
                for child in node.named_children:
                    visit(child, name or parent_name, True)
                return

            if node.type in FUNCTION_NODES:
                name = add_symbol(
                    node,
                    node.child_by_field_name("name"),
                    "function",
                    parent_name,
                )
                for child in node.named_children:
                    visit(child, name or parent_name, False)
                return

            if node.type in METHOD_NODES:
                name = add_symbol(
                    node,
                    node.child_by_field_name("name"),
                    "method" if in_class else "function",
                    parent_name,
                )
                for child in node.named_children:
                    visit(child, name or parent_name, False)
                return

            if node.type == "variable_declarator":
                value = node.child_by_field_name("value")
                if value is not None and value.type in {
                    "arrow_function",
                    "function_expression",
                }:
                    name = add_symbol(
                        node,
                        node.child_by_field_name("name"),
                        "method" if in_class else "function",
                        parent_name,
                        value,
                    )
                    for child in node.named_children:
                        visit(child, name or parent_name, False)
                    return

            for child in node.named_children:
                visit(child, parent_name, in_class)

        visit(root)
        return parse_result(root, symbols)
