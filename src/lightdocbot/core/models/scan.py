"""Models describing a scanned source tree."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from lightdocbot.core.enums import Language


class SourceFile(BaseModel):
    """A single source file discovered during scanning."""

    path: Path
    relative_path: str
    language: Language
    size_bytes: int = 0


class ProjectScanResult(BaseModel):
    """Inventory of source files for a project root."""

    root: Path
    files: list[SourceFile] = Field(default_factory=list)
    languages: list[Language] = Field(default_factory=list)
    skipped_dirs: list[str] = Field(default_factory=list)

    @property
    def file_count(self) -> int:
        return len(self.files)
