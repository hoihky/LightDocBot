"""Facade that runs a documentation job through the LangGraph pipeline."""

from __future__ import annotations

import logging
from pathlib import Path

from lightdocbot.application.agents.doc_writer import DocumentationWriterAgent
from lightdocbot.application.pipeline.graph import build_documentation_graph
from lightdocbot.application.pipeline.nodes import PipelineNodes
from lightdocbot.application.pipeline.state import PipelineState
from lightdocbot.application.services.api_model_builder import ApiModelBuilder
from lightdocbot.application.services.page_planner import PagePlanner
from lightdocbot.core.enums import JobStatus, LlmMode
from lightdocbot.core.models.config import AppSettings
from lightdocbot.core.models.job import DocJobRequest, DocJobResult
from lightdocbot.core.ports.llm import ILlmProvider
from lightdocbot.core.ports.markdown import IMarkdownEmitter, IMarkdownValidator
from lightdocbot.core.ports.mdweb import ISiteGenerator
from lightdocbot.core.ports.parser import IParserRegistry
from lightdocbot.core.ports.scanner import IProjectScanner
from lightdocbot.infrastructure.llm.provider_factory import LlmProviderFactory

logger = logging.getLogger(__name__)


class DocumentationOrchestrator:
    """Single entry point used by the CLI and FastAPI layers."""

    def __init__(
        self,
        *,
        settings: AppSettings,
        scanner: IProjectScanner,
        parser_registry: IParserRegistry,
        emitter: IMarkdownEmitter,
        validator: IMarkdownValidator,
        site_generator: ISiteGenerator,
        llm_factory: LlmProviderFactory,
    ) -> None:
        self._settings = settings
        self._scanner = scanner
        self._parser_registry = parser_registry
        self._emitter = emitter
        self._validator = validator
        self._site_generator = site_generator
        self._llm_factory = llm_factory

    def run(self, request: DocJobRequest) -> DocJobResult:
        mode = request.llm_mode or self._settings.llm.mode
        request = request.model_copy(update={"llm_mode": mode})

        llm_provider = self._create_provider(mode)
        writer = DocumentationWriterAgent(
            llm_provider=llm_provider,
            emitter=self._emitter,
            agent_settings=self._settings.agent,
        )
        nodes = PipelineNodes(
            settings=self._settings,
            scanner=self._scanner,
            api_model_builder=ApiModelBuilder(self._parser_registry),
            page_planner=PagePlanner(),
            writer=writer,
            emitter=self._emitter,
            validator=self._validator,
            site_generator=self._site_generator,
        )
        graph = build_documentation_graph(nodes)

        initial: PipelineState = {
            "request": request,
            "write_attempts": 0,
            "errors": [],
            "validation_errors": [],
        }

        try:
            final_state: PipelineState = graph.invoke(initial)
        except Exception as exc:
            logger.exception("Documentation job failed")
            return DocJobResult(
                status=JobStatus.FAILED,
                source_root=request.source_root,
                markdown_dir=request.markdown_dir,
                html_dir=request.html_dir,
                project_name=request.project_name,
                message=str(exc),
                errors=[str(exc)],
                llm_mode=mode,
            )

        result = final_state.get("result")
        if result is None:
            return DocJobResult(
                status=JobStatus.FAILED,
                source_root=request.source_root,
                message="Pipeline finished without a result",
                errors=["Pipeline finished without a result"],
                llm_mode=mode,
            )
        return result

    def _create_provider(self, mode: LlmMode) -> ILlmProvider:
        return self._llm_factory.create(mode)
