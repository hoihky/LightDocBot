"""FastAPI application factory."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException

from lightdocbot import __version__
from lightdocbot.api.schemas import (
    ConfigSummaryResponse,
    GenerateRequest,
    GenerateResponse,
    HealthResponse,
)
from lightdocbot.composition.container import AppContainer, build_container
from lightdocbot.core.models.job import DocJobRequest


def create_app(container: AppContainer | None = None) -> FastAPI:
    app = FastAPI(
        title="LightDocBot",
        description="Generate API reference Markdown and HTML from source trees",
        version=__version__,
    )
    box = {"container": container or build_container()}

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok", version=__version__)

    @app.get("/config", response_model=ConfigSummaryResponse)
    def config_summary() -> ConfigSummaryResponse:
        settings = box["container"].settings
        return ConfigSummaryResponse(
            llm_mode=settings.llm.mode,
            local_base_url=settings.llm.local.base_url,
            cloud_base_url=settings.llm.cloud.base_url,
            mdweb_cli_path=str(settings.mdweb.cli_path),
            markdown_dir=str(settings.output.markdown_dir),
            html_dir=str(settings.output.html_dir),
        )

    @app.post("/generate", response_model=GenerateResponse)
    def generate(body: GenerateRequest) -> GenerateResponse:
        source = Path(body.source_root).expanduser()
        if not source.is_dir():
            raise HTTPException(status_code=400, detail=f"source_root not found: {source}")

        request = DocJobRequest(
            source_root=source.resolve(),
            markdown_dir=Path(body.markdown_dir).resolve() if body.markdown_dir else None,
            html_dir=Path(body.html_dir).resolve() if body.html_dir else None,
            project_name=body.project_name,
            site_title=body.site_title,
            llm_mode=body.llm_mode,
            skip_html=body.skip_html,
            skip_llm=body.skip_llm,
        )
        result = box["container"].orchestrator.run(request)
        return GenerateResponse(
            job_id=result.job_id,
            status=result.status,
            message=result.message,
            markdown_dir=str(result.markdown_dir) if result.markdown_dir else None,
            html_dir=str(result.html_dir) if result.html_dir else None,
            project_name=result.project_name,
            languages=result.languages,
            module_count=result.module_count,
            type_count=result.type_count,
            page_count=result.page_count,
            errors=result.errors,
            llm_mode=result.llm_mode,
        )

    return app
