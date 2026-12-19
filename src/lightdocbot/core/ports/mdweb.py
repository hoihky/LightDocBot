"""Port for rendering Markdown into a static HTML site via MDWeb."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class ISiteGenerator(ABC):
    """Invokes an external static-site generator (MDWeb)."""

    @abstractmethod
    def generate(
        self,
        source_dir: Path,
        output_dir: Path,
        *,
        title: str | None = None,
    ) -> Path:
        """Generate HTML from *source_dir* into *output_dir*; return output path."""
