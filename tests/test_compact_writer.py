from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from lightdocbot.application.agents.compact_writer import CompactPageWriter
from lightdocbot.application.services.api_model_builder import ApiModelBuilder
from lightdocbot.application.services.page_planner import PagePlanner
from lightdocbot.core.enums import LlmMode
from lightdocbot.core.models.config import AgentSettings
from lightdocbot.core.ports.llm import ILlmProvider
from lightdocbot.infrastructure.markdown.site_builder import MarkdownSiteBuilder
from lightdocbot.infrastructure.parsing.parser_registry import ParserRegistry
from lightdocbot.infrastructure.scanning.project_scanner import ProjectScanner


class _FakeChat:
    def invoke(self, messages):  # noqa: ANN001
        draft = messages[-1].content
        # Echo a slightly improved page using the draft's front matter.
        return SimpleNamespace(
            content=(
                "---\ntitle: Fake\norder: 0\n---\n\n"
                "# Fake\n\nImproved summary for the API page.\n"
            ),
            additional_kwargs={},
        )


class _FakeProvider(ILlmProvider):
    def mode(self) -> LlmMode:
        return LlmMode.LOCAL

    def create_chat_model(self):  # noqa: ANN201
        return _FakeChat()

    def describe(self) -> str:
        return "fake"


def test_compact_writer_updates_pages(python_toy: Path, tmp_path: Path) -> None:
    scan = ProjectScanner().scan(python_toy)
    api_model = ApiModelBuilder(ParserRegistry.with_defaults()).build(scan, "python_toy")
    plan = PagePlanner().plan(api_model)
    out = tmp_path / "md"
    emitter = MarkdownSiteBuilder()
    emitter.emit_deterministic(api_model, plan, out)

    writer = CompactPageWriter(
        llm_provider=_FakeProvider(),
        emitter=emitter,
        agent_settings=AgentSettings(max_context_chars=2000),
    )
    updated = writer.enrich_site(api_model=api_model, page_plan=plan, markdown_dir=out)
    assert updated > 0
    assert "Improved summary" in (out / "index.md").read_text(encoding="utf-8")
