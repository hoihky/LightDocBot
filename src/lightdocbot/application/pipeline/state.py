"""Shared state for the documentation LangGraph pipeline."""

from __future__ import annotations

from typing import Any, TypedDict

from lightdocbot.core.models.api import ApiModel
from lightdocbot.core.models.job import DocJobRequest, DocJobResult
from lightdocbot.core.models.pages import PagePlan
from lightdocbot.core.models.scan import ProjectScanResult


class PipelineState(TypedDict, total=False):
    """Mutable graph state passed between pipeline nodes."""

    request: DocJobRequest
    scan: ProjectScanResult
    api_model: ApiModel
    page_plan: PagePlan
    markdown_dir: str
    html_dir: str
    validation_errors: list[str]
    write_attempts: int
    used_llm: bool
    result: DocJobResult
    errors: list[str]
    # Opaque bag for adapters / debugging
    extras: dict[str, Any]
