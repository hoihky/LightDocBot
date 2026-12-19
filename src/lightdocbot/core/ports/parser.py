"""Ports for language-specific API symbol extraction."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from lightdocbot.core.enums import Language
from lightdocbot.core.models.api import ApiModule
from lightdocbot.core.models.scan import SourceFile


class ILanguageParser(ABC):
    """Strategy interface for extracting API symbols from one language."""

    @property
    @abstractmethod
    def language(self) -> Language:
        """Language this parser handles."""

    @abstractmethod
    def can_parse(self, path: Path) -> bool:
        """Return True if this parser should handle *path*."""

    @abstractmethod
    def parse_file(self, path: Path, source: str) -> list[ApiModule]:
        """Parse *source* and return one or more modules/namespaces."""


class IParserRegistry(ABC):
    """Registry that maps source files to language parsers."""

    @abstractmethod
    def register(self, parser: ILanguageParser) -> None:
        """Register a language parser strategy."""

    @abstractmethod
    def resolve(self, source_file: SourceFile) -> ILanguageParser | None:
        """Find a parser for *source_file*, or None if unsupported."""

    @abstractmethod
    def all_parsers(self) -> list[ILanguageParser]:
        """Return all registered parsers."""
