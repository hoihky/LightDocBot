"""Filesystem project scanner with exclude-dir support."""

from __future__ import annotations

import logging
from pathlib import Path

from lightdocbot.core.enums import Language
from lightdocbot.core.models.config import ScanningSettings
from lightdocbot.core.models.scan import ProjectScanResult, SourceFile
from lightdocbot.core.ports.scanner import IProjectScanner

logger = logging.getLogger(__name__)

_EXTENSION_LANGUAGE: dict[str, Language] = {
    ".py": Language.PYTHON,
    ".cs": Language.CSHARP,
    ".h": Language.CPP,
    ".hpp": Language.CPP,
    ".hh": Language.CPP,
    ".cpp": Language.CPP,
    ".cc": Language.CPP,
    ".cxx": Language.CPP,
}


class ProjectScanner(IProjectScanner):
    """Walk a source root and collect parseable source files."""

    def __init__(self, settings: ScanningSettings | None = None) -> None:
        self._settings = settings or ScanningSettings()
        self._include = {
            ext.lower() if ext.startswith(".") else f".{ext.lower()}"
            for ext in self._settings.include_extensions
        }
        self._exclude = set(self._settings.exclude_dirs)

    def scan(self, root: Path) -> ProjectScanResult:
        root = root.resolve()
        if not root.is_dir():
            raise FileNotFoundError(f"Source root does not exist: {root}")

        files: list[SourceFile] = []
        skipped_dirs: list[str] = []
        languages: set[Language] = set()

        for path in root.rglob("*"):
            if path.is_dir():
                if path.name in self._exclude:
                    skipped_dirs.append(str(path.relative_to(root)))
                continue

            if not path.is_file():
                continue

            if any(part in self._exclude for part in path.relative_to(root).parts[:-1]):
                continue

            suffix = path.suffix.lower()
            if suffix not in self._include:
                continue

            language = _EXTENSION_LANGUAGE.get(suffix, Language.UNKNOWN)
            if language is Language.UNKNOWN:
                continue

            relative = str(path.relative_to(root)).replace("\\", "/")
            try:
                size = path.stat().st_size
            except OSError:
                size = 0

            files.append(
                SourceFile(
                    path=path,
                    relative_path=relative,
                    language=language,
                    size_bytes=size,
                )
            )
            languages.add(language)

        files.sort(key=lambda item: item.relative_path)
        logger.info(
            "Scanned %s: %d files, languages=%s",
            root,
            len(files),
            sorted(lang.value for lang in languages),
        )
        return ProjectScanResult(
            root=root,
            files=files,
            languages=sorted(languages, key=lambda lang: lang.value),
            skipped_dirs=sorted(set(skipped_dirs)),
        )
