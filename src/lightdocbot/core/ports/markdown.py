"""Ports for emitting and validating Markdown documentation sites."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from lightdocbot.core.models.api import ApiModel
from lightdocbot.core.models.pages import PagePlan


class IMarkdownEmitter(ABC):
    """Writes Markdown pages into an MDWeb-ready folder layout."""

    @abstractmethod
    def emit_scaffold(self, plan: PagePlan, output_dir: Path) -> list[Path]:
        """Create directories and placeholder pages from *plan*."""

    @abstractmethod
    def write_page(self, output_dir: Path, relative_path: str, content: str) -> Path:
        """Write a single Markdown page relative to *output_dir*."""

    @abstractmethod
    def emit_deterministic(
        self,
        api_model: ApiModel,
        plan: PagePlan,
        output_dir: Path,
    ) -> list[Path]:
        """Generate complete Markdown without an LLM (signature-accurate baseline)."""


class IMarkdownValidator(ABC):
    """Validates generated Markdown against MDWeb conventions."""

    @abstractmethod
    def validate(self, markdown_dir: Path, plan: PagePlan) -> list[str]:
        """Return a list of validation error messages (empty means success)."""
