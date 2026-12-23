"""Build a normalized ApiModel from a project scan + language parsers."""

from __future__ import annotations

import logging
from pathlib import Path

from lightdocbot.core.models.api import ApiModel, ApiModule
from lightdocbot.core.models.scan import ProjectScanResult
from lightdocbot.core.ports.parser import IParserRegistry

logger = logging.getLogger(__name__)


def _privacy_safe_source_path(module: ApiModule, relative_path: str) -> None:
    """Rewrite absolute machine paths to repo-relative paths before they leave core."""
    module.source_path = relative_path
    for api_type in module.types:
        api_type.source_path = relative_path
        for method in api_type.methods:
            method.source_path = relative_path
    for function in module.functions:
        function.source_path = relative_path


class ApiModelBuilder:
    """Parse scanned files and merge modules into one ApiModel."""

    def __init__(self, registry: IParserRegistry) -> None:
        self._registry = registry

    def build(self, scan: ProjectScanResult, project_name: str | None = None) -> ApiModel:
        modules: list[ApiModule] = []
        for source_file in scan.files:
            parser = self._registry.resolve(source_file)
            if parser is None:
                logger.debug("No parser for %s", source_file.relative_path)
                continue
            try:
                text = Path(source_file.path).read_text(encoding="utf-8")
            except OSError as exc:
                logger.warning("Could not read %s: %s", source_file.relative_path, exc)
                continue
            parsed = parser.parse_file(source_file.path, text)
            for module in parsed:
                _privacy_safe_source_path(module, source_file.relative_path)
            modules.extend(parsed)

        merged = self._merge_modules(modules)
        name = project_name or scan.root.name
        # Prefer project name over absolute root so dumps/Markdown never embed home paths.
        return ApiModel(
            project_name=name,
            root=name,
            modules=merged,
            languages=list(scan.languages),
        )

    def _merge_modules(self, modules: list[ApiModule]) -> list[ApiModule]:
        by_key: dict[tuple[str, str], ApiModule] = {}
        for module in modules:
            key = (module.language.value, module.qualified_name)
            existing = by_key.get(key)
            if existing is None:
                by_key[key] = module.model_copy(deep=True)
                continue
            existing.types.extend(module.types)
            existing.functions.extend(module.functions)
            if not existing.doc and module.doc:
                existing.doc = module.doc
        return sorted(by_key.values(), key=lambda m: (m.language.value, m.qualified_name))
