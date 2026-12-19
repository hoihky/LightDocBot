"""Template Method base for language parsers."""

from __future__ import annotations

import logging
from abc import abstractmethod
from pathlib import Path

from lightdocbot.core.enums import Language
from lightdocbot.core.models.api import ApiModule
from lightdocbot.core.ports.parser import ILanguageParser

logger = logging.getLogger(__name__)


class BaseLanguageParser(ILanguageParser):
    """Shared skeleton: extension gate + safe parse wrapper."""

    def __init__(self, extensions: set[str]) -> None:
        self._extensions = {ext.lower() for ext in extensions}

    @property
    @abstractmethod
    def language(self) -> Language:
        raise NotImplementedError

    def can_parse(self, path: Path) -> bool:
        return path.suffix.lower() in self._extensions

    def parse_file(self, path: Path, source: str) -> list[ApiModule]:
        try:
            return self._parse_source(path, source)
        except Exception:
            logger.exception("Failed to parse %s with %s", path, type(self).__name__)
            return []

    @abstractmethod
    def _parse_source(self, path: Path, source: str) -> list[ApiModule]:
        """Language-specific extraction implemented by subclasses."""
