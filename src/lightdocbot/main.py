"""Typer CLI entry point for LightDocBot."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from lightdocbot import __version__
from lightdocbot.api.app import create_app
from lightdocbot.composition.container import build_container
from lightdocbot.core.enums import JobStatus, LlmMode
from lightdocbot.core.models.job import DocJobRequest

app = typer.Typer(
    name="lightdocbot",
    help="Generate API reference docs (Markdown + HTML via MDWeb) from source trees.",
    add_completion=False,
)
console = Console()


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


@app.callback()
def main_callback(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable debug logging"),
) -> None:
    _configure_logging(verbose)


@app.command("version")
def version_cmd() -> None:
    """Print the package version."""
    console.print(__version__)


@app.command("generate")
def generate_cmd(
    source: Path = typer.Argument(..., exists=True, file_okay=False, help="Source project root"),
    markdown_dir: Optional[Path] = typer.Option(
        None, "--markdown-dir", "-m", help="Output directory for Markdown"
    ),
    html_dir: Optional[Path] = typer.Option(
        None, "--html-dir", "-o", help="Output directory for HTML"
    ),
    project_name: Optional[str] = typer.Option(None, "--name", help="Project display name"),
    site_title: Optional[str] = typer.Option(None, "--title", help="MDWeb site title"),
    llm_mode: Optional[LlmMode] = typer.Option(
        None, "--llm-mode", help="Override LLM mode: local or cloud"
    ),
    skip_html: bool = typer.Option(False, "--skip-html", help="Only write Markdown"),
    skip_llm: bool = typer.Option(
        False, "--skip-llm", help="Deterministic docs only (no LLM narrative)"
    ),
    config: Optional[Path] = typer.Option(
        None, "--config", "-c", help="Path to YAML config (default: config/default.yaml)"
    ),
) -> None:
    """Scan a source tree and generate API reference documentation."""
    container = build_container(config)
    request = DocJobRequest(
        source_root=source.resolve(),
        markdown_dir=markdown_dir.resolve() if markdown_dir else None,
        html_dir=html_dir.resolve() if html_dir else None,
        project_name=project_name,
        site_title=site_title,
        llm_mode=llm_mode,
        skip_html=skip_html,
        skip_llm=skip_llm,
        config_path=config,
    )
    console.print(f"[bold]LightDocBot[/bold] v{__version__}")
    console.print(f"Source: {request.source_root}")
    console.print(f"LLM mode: {llm_mode or container.settings.llm.mode.value}")

    result = container.orchestrator.run(request)

    table = Table(title="Job Result")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("job_id", result.job_id)
    table.add_row("status", result.status.value)
    table.add_row("project", result.project_name or "")
    table.add_row("languages", ", ".join(result.languages))
    table.add_row("modules", str(result.module_count))
    table.add_row("types", str(result.type_count))
    table.add_row("pages", str(result.page_count))
    table.add_row("markdown", str(result.markdown_dir or ""))
    table.add_row("html", str(result.html_dir or ""))
    table.add_row("message", result.message or "")
    console.print(table)

    if result.errors:
        console.print("[red]Errors:[/red]")
        for error in result.errors:
            console.print(f"  - {error}")

    if result.status is not JobStatus.SUCCEEDED:
        raise typer.Exit(code=1)


@app.command("serve")
def serve_cmd(
    host: str = typer.Option("127.0.0.1", help="Bind host"),
    port: int = typer.Option(8000, help="Bind port"),
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="YAML config path"),
) -> None:
    """Start the FastAPI HTTP server."""
    container = build_container(config)
    api = create_app(container)
    console.print(f"Serving LightDocBot on http://{host}:{port}")
    uvicorn.run(api, host=host, port=port, log_level="info")


if __name__ == "__main__":
    app()
