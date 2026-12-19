from __future__ import annotations

from pathlib import Path

from lightdocbot.application.services.api_model_builder import ApiModelBuilder
from lightdocbot.application.services.page_planner import PagePlanner
from lightdocbot.infrastructure.markdown.site_builder import MarkdownSiteBuilder
from lightdocbot.infrastructure.markdown.validator import MarkdownSiteValidator
from lightdocbot.infrastructure.parsing.parser_registry import ParserRegistry
from lightdocbot.infrastructure.scanning.project_scanner import ProjectScanner


def test_deterministic_markdown_validates(python_toy: Path, tmp_path: Path) -> None:
    scan = ProjectScanner().scan(python_toy)
    api_model = ApiModelBuilder(ParserRegistry.with_defaults()).build(scan, "python_toy")
    plan = PagePlanner().plan(api_model, site_title="Python Toy API")
    out = tmp_path / "md"
    MarkdownSiteBuilder().emit_deterministic(api_model, plan, out)
    errors = MarkdownSiteValidator().validate(out, plan)
    assert errors == []
    assert (out / "index.md").is_file()
    text = (out / "index.md").read_text(encoding="utf-8")
    assert text.startswith("---")
    assert "title:" in text
