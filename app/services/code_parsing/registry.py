"""Registry for the supported Tree-sitter language adapters."""

from app.services.code_parsing.javascript_parser import JavaScriptParser
from app.services.code_parsing.models import ParseResult, ParserAdapter
from app.services.code_parsing.python_parser import PythonParser
from app.services.code_parsing.typescript_parser import TypeScriptParser


class ParserRegistry:
    def __init__(self) -> None:
        self._parsers: dict[str, ParserAdapter] = {
            "Python": PythonParser(),
            "JavaScript": JavaScriptParser(),
            "TypeScript": TypeScriptParser(),
        }

    def supports(self, language: str) -> bool:
        return language in self._parsers

    def parse(
        self,
        language: str,
        source: bytes,
        path: str,
    ) -> ParseResult:
        parser = self._parsers.get(language)
        if parser is None:
            return ParseResult(
                status="unsupported",
                error=f"No parser is registered for {language}.",
            )
        return parser.parse(source, path)


parser_registry = ParserRegistry()
