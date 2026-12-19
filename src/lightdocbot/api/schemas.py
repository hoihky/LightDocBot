"""HTTP request/response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from lightdocbot.core.enums import JobStatus, LlmMode


class GenerateRequest(BaseModel):
    """Body for POST /generate."""

    source_root: str = Field(..., description="Path to the project source root")
    markdown_dir: str | None = None
    html_dir: str | None = None
    project_name: str | None = None
    site_title: str | None = None
    llm_mode: LlmMode | None = None
    skip_html: bool = False
    skip_llm: bool = False


class GenerateResponse(BaseModel):
    job_id: str
    status: JobStatus
    message: str | None = None
    markdown_dir: str | None = None
    html_dir: str | None = None
    project_name: str | None = None
    languages: list[str] = Field(default_factory=list)
    module_count: int = 0
    type_count: int = 0
    page_count: int = 0
    errors: list[str] = Field(default_factory=list)
    llm_mode: LlmMode | None = None


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str


class ConfigSummaryResponse(BaseModel):
    llm_mode: LlmMode
    local_base_url: str
    cloud_base_url: str
    mdweb_cli_path: str
    markdown_dir: str
    html_dir: str
