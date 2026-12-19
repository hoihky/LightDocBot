"""LangGraph node callables for the documentation pipeline."""

from __future__ import annotations

import logging
from pathlib import Path

from lightdocbot.application.agents.doc_writer import DocumentationWriterAgent
from lightdocbot.application.pipeline.state import PipelineState
from lightdocbot.application.services.api_model_builder import ApiModelBuilder
from lightdocbot.application.services.page_planner import PagePlanner
from lightdocbot.core.enums import JobStatus
from lightdocbot.core.models.config import AppSettings
from lightdocbot.core.models.job import DocJobResult
from lightdocbot.core.ports.markdown import IMarkdownEmitter, IMarkdownValidator
from lightdocbot.core.ports.mdweb import ISiteGenerator
from lightdocbot.core.ports.scanner import IProjectScanner

logger = logging.getLogger(__name__)


class PipelineNodes:
    """Groups node functions that close over shared collaborators."""

    def __init__(
        self,
        *,
        settings: AppSettings,
        scanner: IProjectScanner,
        api_model_builder: ApiModelBuilder,
        page_planner: PagePlanner,
        writer: DocumentationWriterAgent,
        emitter: IMarkdownEmitter,
        validator: IMarkdownValidator,
        site_generator: ISiteGenerator,
    ) -> None:
        self._settings = settings
        self._scanner = scanner
        self._api_model_builder = api_model_builder
        self._page_planner = page_planner
        self._writer = writer
        self._emitter = emitter
        self._validator = validator
        self._site_generator = site_generator

    def scan_tree(self, state: PipelineState) -> PipelineState:
        request = state["request"]
        scan = self._scanner.scan(request.source_root)
        return {"scan": scan}

    def parse_symbols(self, state: PipelineState) -> PipelineState:
        request = state["request"]
        scan = state["scan"]
        api_model = self._api_model_builder.build(
            scan,
            project_name=request.project_name or scan.root.name,
        )
        return {"api_model": api_model}

    def build_api_model(self, state: PipelineState) -> PipelineState:
        # Normalization already happens in ApiModelBuilder; node kept for graph clarity.
        return {}

    def plan_pages(self, state: PipelineState) -> PipelineState:
        request = state["request"]
        api_model = state["api_model"]
        title = request.site_title or self._settings.mdweb.site_title
        plan = self._page_planner.plan(api_model, site_title=title)
        return {"page_plan": plan}

    def write_markdown(self, state: PipelineState) -> PipelineState:
        request = state["request"]
        api_model = state["api_model"]
        plan = state["page_plan"]
        markdown_dir = Path(
            request.markdown_dir or self._settings.output.markdown_dir
        ).resolve()
        attempts = int(state.get("write_attempts") or 0) + 1
        use_llm = not request.skip_llm
        used = self._writer.write_site(
            api_model=api_model,
            page_plan=plan,
            markdown_dir=markdown_dir,
            use_llm=use_llm,
        )
        return {
            "markdown_dir": str(markdown_dir),
            "write_attempts": attempts,
            "used_llm": used,
            "validation_errors": [],
        }

    def validate_markdown(self, state: PipelineState) -> PipelineState:
        plan = state["page_plan"]
        markdown_dir = Path(state["markdown_dir"])
        errors = self._validator.validate(markdown_dir, plan)
        if errors:
            logger.warning("Markdown validation issues: %s", errors)
            # Attempt deterministic rewrite before retrying LLM repair.
            max_retries = self._settings.agent.max_write_retries
            attempts = int(state.get("write_attempts") or 0)
            if attempts <= max_retries:
                self._writer.repair_site(
                    api_model=state["api_model"],
                    page_plan=plan,
                    markdown_dir=markdown_dir,
                    errors=errors,
                )
                errors = self._validator.validate(markdown_dir, plan)
        return {"validation_errors": errors}

    def render_html(self, state: PipelineState) -> PipelineState:
        request = state["request"]
        if request.skip_html:
            return {"html_dir": None}  # type: ignore[typeddict-item]

        markdown_dir = Path(state["markdown_dir"])
        html_dir = Path(request.html_dir or self._settings.output.html_dir).resolve()
        title = request.site_title or state["page_plan"].site_title
        self._site_generator.generate(markdown_dir, html_dir, title=title)
        return {"html_dir": str(html_dir)}

    def finalize(self, state: PipelineState) -> PipelineState:
        request = state["request"]
        api_model = state.get("api_model")
        plan = state.get("page_plan")
        errors = list(state.get("errors") or [])
        validation = list(state.get("validation_errors") or [])
        if validation:
            errors.extend(validation)

        status = JobStatus.SUCCEEDED if not errors else JobStatus.FAILED
        result = DocJobResult(
            status=status,
            source_root=request.source_root,
            markdown_dir=Path(state["markdown_dir"]) if state.get("markdown_dir") else None,
            html_dir=Path(state["html_dir"]) if state.get("html_dir") else None,
            project_name=api_model.project_name if api_model else request.project_name,
            languages=[lang.value for lang in (api_model.languages if api_model else [])],
            module_count=len(api_model.modules) if api_model else 0,
            type_count=len(api_model.iter_types()) if api_model else 0,
            page_count=len(plan.pages) if plan else 0,
            message="Documentation generated" if status is JobStatus.SUCCEEDED else "Completed with errors",
            errors=errors,
            llm_mode=request.llm_mode,
        )
        return {"result": result}


def route_after_validate(state: PipelineState) -> str:
    """Conditional edge: retry write or continue to HTML render."""
    errors = state.get("validation_errors") or []
    attempts = int(state.get("write_attempts") or 0)
    # Nodes already attempted one repair inside validate; only loop for fresh rewrite.
    if errors and attempts < 1:
        return "write_markdown"
    return "render_html"
