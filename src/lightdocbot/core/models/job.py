"""Documentation job request and result models."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, Field

from lightdocbot.core.enums import JobStatus, LlmMode


class DocJobRequest(BaseModel):
    """Input parameters for a documentation generation job."""

    source_root: Path
    markdown_dir: Path | None = None
    html_dir: Path | None = None
    project_name: str | None = None
    site_title: str | None = None
    llm_mode: LlmMode | None = None
    skip_html: bool = False
    skip_llm: bool = False
    config_path: Path | None = None


class DocJobResult(BaseModel):
    """Outcome of a documentation generation job."""

    job_id: str = Field(default_factory=lambda: str(uuid4()))
    status: JobStatus = JobStatus.PENDING
    source_root: Path | None = None
    markdown_dir: Path | None = None
    html_dir: Path | None = None
    project_name: str | None = None
    languages: list[str] = Field(default_factory=list)
    module_count: int = 0
    type_count: int = 0
    page_count: int = 0
    message: str | None = None
    errors: list[str] = Field(default_factory=list)
    llm_mode: LlmMode | None = None
