"""Ports (interfaces) that infrastructure adapters implement."""

from lightdocbot.core.ports.llm import ILlmProvider
from lightdocbot.core.ports.markdown import IMarkdownEmitter, IMarkdownValidator
from lightdocbot.core.ports.mdweb import ISiteGenerator
from lightdocbot.core.ports.parser import ILanguageParser, IParserRegistry
from lightdocbot.core.ports.scanner import IProjectScanner

__all__ = [
    "ILanguageParser",
    "ILlmProvider",
    "IMarkdownEmitter",
    "IMarkdownValidator",
    "IParserRegistry",
    "IProjectScanner",
    "ISiteGenerator",
]
