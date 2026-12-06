"""TypeScript and TSX Tree-sitter adapter."""

from pathlib import PurePosixPath

from tree_sitter import Language, Parser
import tree_sitter_typescript

from app.services.code_parsing.javascript_parser import JavaScriptParser
from app.services.code_parsing.models import ParseResult


class TypeScriptParser(JavaScriptParser):
    def __init__(self) -> None:
        self._typescript = Language(
            tree_sitter_typescript.language_typescript()
        )
        self._tsx = Language(tree_sitter_typescript.language_tsx())

    def parse(self, source: bytes, path: str) -> ParseResult:
        language = (
            self._tsx
            if PurePosixPath(path).suffix.lower() == ".tsx"
            else self._typescript
        )
        parser = Parser(language)
        root = parser.parse(source).root_node
        return self._extract_tree(source, root)
