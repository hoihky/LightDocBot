"""Registry that resolves language parsers by file extension."""

from __future__ import annotations

from lightdocbot.core.models.scan import SourceFile
from lightdocbot.core.ports.parser import ILanguageParser, IParserRegistry
from lightdocbot.infrastructure.parsing.cpp_parser import CppParser
from lightdocbot.infrastructure.parsing.csharp_parser import CSharpParser
from lightdocbot.infrastructure.parsing.python_parser import PythonParser


class ParserRegistry(IParserRegistry):
    """Simple ordered registry of language parser strategies."""

    def __init__(self, parsers: list[ILanguageParser] | None = None) -> None:
        self._parsers: list[ILanguageParser] = list(parsers or [])

    @classmethod
    def with_defaults(cls) -> ParserRegistry:
        return cls([PythonParser(), CSharpParser(), CppParser()])

    def register(self, parser: ILanguageParser) -> None:
        self._parsers.append(parser)

    def resolve(self, source_file: SourceFile) -> ILanguageParser | None:
        for parser in self._parsers:
            if parser.can_parse(source_file.path):
                return parser
        return None

    def all_parsers(self) -> list[ILanguageParser]:
        return list(self._parsers)
