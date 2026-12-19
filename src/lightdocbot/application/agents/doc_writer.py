"""Documentation writer: compact (local-friendly) or deepagents (large models)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from lightdocbot.application.agents.compact_writer import CompactPageWriter
from lightdocbot.application.agents.prompts import (
    DOC_WRITER_SYSTEM_PROMPT,
    build_repair_instruction,
    build_write_instruction,
)
from lightdocbot.application.agents.tools import DocumentationToolset
from lightdocbot.core.enums import WriterMode
from lightdocbot.core.models.api import ApiModel
from lightdocbot.core.models.config import AgentSettings
from lightdocbot.core.models.pages import PagePlan
from lightdocbot.core.ports.llm import ILlmProvider
from lightdocbot.core.ports.markdown import IMarkdownEmitter

logger = logging.getLogger(__name__)


class DocumentationWriterAgent:
    """Facade for narrative Markdown writing over a deterministic baseline."""

    def __init__(
        self,
        *,
        llm_provider: ILlmProvider,
        emitter: IMarkdownEmitter,
        agent_settings: AgentSettings | None = None,
    ) -> None:
        self._llm_provider = llm_provider
        self._emitter = emitter
        self._agent_settings = agent_settings or AgentSettings()

    def write_site(
        self,
        *,
        api_model: ApiModel,
        page_plan: PagePlan,
        markdown_dir: Path,
        use_llm: bool = True,
    ) -> bool:
        """Write Markdown pages. Returns True if an LLM pass ran successfully."""
        markdown_dir.mkdir(parents=True, exist_ok=True)

        # Always emit a deterministic baseline so the pipeline works offline.
        self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)

        if not use_llm:
            logger.info("Skipping LLM writer; deterministic Markdown only.")
            return False

        mode = self._agent_settings.writer_mode
        if mode is WriterMode.COMPACT:
            return self._write_compact(api_model, page_plan, markdown_dir)
        return self._write_deep(api_model, page_plan, markdown_dir)

    def repair_site(
        self,
        *,
        api_model: ApiModel,
        page_plan: PagePlan,
        markdown_dir: Path,
        errors: list[str],
    ) -> None:
        if not errors:
            return
        if self._agent_settings.writer_mode is WriterMode.COMPACT:
            # Re-run compact enrichment; validation usually needs front matter / headings
            # which the deterministic baseline already satisfies after rewrite.
            self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)
            self._write_compact(api_model, page_plan, markdown_dir)
            return

        toolset = DocumentationToolset(
            api_model=api_model,
            page_plan=page_plan,
            markdown_dir=markdown_dir,
            emitter=self._emitter,
        )
        try:
            agent = self._create_deep_agent(toolset)
            agent.invoke(
                {
                    "messages": [
                        {
                            "role": "user",
                            "content": build_repair_instruction(errors),
                        }
                    ]
                }
            )
        except Exception as exc:
            logger.warning("LLM repair pass failed: %s", exc)
            self._emitter.emit_deterministic(api_model, page_plan, markdown_dir)

    def _write_compact(
        self,
        api_model: ApiModel,
        page_plan: PagePlan,
        markdown_dir: Path,
    ) -> bool:
        writer = CompactPageWriter(
            llm_provider=self._llm_provider,
            emitter=self._emitter,
            agent_settings=self._agent_settings,
        )
        try:
            updated = writer.enrich_site(
                api_model=api_model,
                page_plan=page_plan,
                markdown_dir=markdown_dir,
            )
            logger.info("Compact writer finished (%d pages updated)", updated)
            return updated > 0
        except Exception as exc:
            logger.warning(
                "Compact LLM writer failed (%s). Keeping deterministic Markdown baseline.",
                exc,
            )
            return False

    def _write_deep(
        self,
        api_model: ApiModel,
        page_plan: PagePlan,
        markdown_dir: Path,
    ) -> bool:
        toolset = DocumentationToolset(
            api_model=api_model,
            page_plan=page_plan,
            markdown_dir=markdown_dir,
            emitter=self._emitter,
        )
        try:
            agent = self._create_deep_agent(toolset)
        except Exception as exc:
            logger.warning(
                "Could not create deep agent (%s); falling back to compact writer.",
                exc,
            )
            return self._write_compact(api_model, page_plan, markdown_dir)

        instruction = build_write_instruction(
            project_name=api_model.project_name,
            page_count=len(page_plan.pages),
            markdown_dir=str(markdown_dir),
        )
        try:
            agent.invoke({"messages": [{"role": "user", "content": instruction}]})
            return True
        except Exception as exc:
            logger.warning(
                "Deep LLM writer failed (%s); falling back to compact writer.",
                exc,
            )
            return self._write_compact(api_model, page_plan, markdown_dir)

    def _create_deep_agent(self, toolset: DocumentationToolset) -> Any:
        model = self._llm_provider.create_chat_model()
        tools = toolset.as_langchain_tools()

        try:
            from deepagents import create_deep_agent

            return create_deep_agent(
                model=model,
                tools=tools,
                system_prompt=DOC_WRITER_SYSTEM_PROMPT,
            )
        except Exception as deep_exc:
            logger.info(
                "deepagents unavailable (%s); falling back to langgraph create_react_agent.",
                deep_exc,
            )
            from langgraph.prebuilt import create_react_agent

            return create_react_agent(
                model,
                tools=tools,
                prompt=DOC_WRITER_SYSTEM_PROMPT,
            )
