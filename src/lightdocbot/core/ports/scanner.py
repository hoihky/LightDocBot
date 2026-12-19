"""Port for scanning a project source tree."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from lightdocbot.core.models.scan import ProjectScanResult


class IProjectScanner(ABC):
    """Walks a source root and returns an inventory of parseable files."""

    @abstractmethod
    def scan(self, root: Path) -> ProjectScanResult:
        """Scan *root* and return discovered source files."""
