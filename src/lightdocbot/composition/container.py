"""Wires ports to adapters from AppSettings (simple DI container)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from lightdocbot.application.services.documentation_orchestrator import (
    DocumentationOrchestrator,
)
from lightdocbot.core.models.config import AppSettings
from lightdocbot.infrastructure.config_loader import load_settings
from lightdocbot.infrastructure.llm.provider_factory import LlmProviderFactory
from lightdocbot.infrastructure.markdown.site_builder import MarkdownSiteBuilder
from lightdocbot.infrastructure.markdown.validator import MarkdownSiteValidator
from lightdocbot.infrastructure.mdweb.cli_adapter import MdWebCliAdapter
from lightdocbot.infrastructure.parsing.parser_registry import ParserRegistry
from lightdocbot.infrastructure.scanning.project_scanner import ProjectScanner


@dataclass
class AppContainer:
    """Hold constructed application services."""

    settings: AppSettings
    orchestrator: DocumentationOrchestrator


def build_container(config_path: Path | None = None) -> AppContainer:
    settings = load_settings(config_path)
    scanner = ProjectScanner(settings.scanning)
    registry = ParserRegistry.with_defaults()
    emitter = MarkdownSiteBuilder()
    validator = MarkdownSiteValidator()
    site_generator = MdWebCliAdapter(settings.mdweb)
    llm_factory = LlmProviderFactory(settings.llm)

    orchestrator = DocumentationOrchestrator(
        settings=settings,
        scanner=scanner,
        parser_registry=registry,
        emitter=emitter,
        validator=validator,
        site_generator=site_generator,
        llm_factory=llm_factory,
    )
    return AppContainer(settings=settings, orchestrator=orchestrator)
