from __future__ import annotations

from pathlib import Path

import pytest

from lightdocbot.core.models.config import MdWebSettings
from lightdocbot.infrastructure.config_loader import load_settings
from lightdocbot.infrastructure.mdweb.cli_adapter import MdWebCliAdapter
from lightdocbot.infrastructure.markdown.site_builder import MarkdownSiteBuilder
from lightdocbot.application.services.api_model_builder import ApiModelBuilder
from lightdocbot.application.services.page_planner import PagePlanner
from lightdocbot.infrastructure.parsing.parser_registry import ParserRegistry
from lightdocbot.infrastructure.scanning.project_scanner import ProjectScanner


def test_mdweb_generate_html(python_toy: Path, tmp_path: Path, repo_root: Path) -> None:
    settings = load_settings()
    cli = Path(settings.mdweb.cli_path)
    if not cli.exists():
        pytest.skip(f"MDWeb CLI not found at {cli}")

    scan = ProjectScanner().scan(python_toy)
    api_model = ApiModelBuilder(ParserRegistry.with_defaults()).build(scan, "python_toy")
    plan = PagePlanner().plan(api_model)
    md_dir = tmp_path / "md"
    html_dir = tmp_path / "html"
    MarkdownSiteBuilder().emit_deterministic(api_model, plan, md_dir)

    adapter = MdWebCliAdapter(
        MdWebSettings(
            cli_path=cli,
            theme_path=settings.mdweb.theme_path,
            site_title="Python Toy API",
            footer=settings.mdweb.footer,
        )
    )
    out = adapter.generate(md_dir, html_dir, title="Python Toy API")
    assert out.is_dir()
    assert (html_dir / "index.html").is_file() or any(html_dir.rglob("*.html"))
