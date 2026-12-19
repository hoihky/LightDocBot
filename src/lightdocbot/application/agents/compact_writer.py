"""Page-by-page LLM enrichment that fits small local context windows."""

from __future__ import annotations

import logging
import re
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage

from lightdocbot.core.enums import PageKind
from lightdocbot.core.models.api import ApiModel, ApiModule, ApiType
from lightdocbot.core.models.config import AgentSettings
from lightdocbot.core.models.pages import PagePlan, PlannedPage
from lightdocbot.core.ports.llm import ILlmProvider
from lightdocbot.core.ports.markdown import IMarkdownEmitter

logger = logging.getLogger(__name__)

_COMPACT_SYSTEM = (
    "You write short API reference Markdown for MDWeb. "
    "Keep the YAML front matter (title, order) unchanged. "
    "Do not invent APIs. Keep signatures accurate. "
    "Reply with the full Markdown page only — no preamble."
)

_FRONT_MATTER_RE = re.compile(r"^---\s*\n.*?\n---\s*\n", re.DOTALL)


class CompactPageWriter:
    """Enrich each planned page with one small LLM call (no tool loop)."""

    def __init__(
        self,
        *,
        llm_provider: ILlmProvider,
        emitter: IMarkdownEmitter,
        agent_settings: AgentSettings,
    ) -> None:
        self._llm_provider = llm_provider
        self._emitter = emitter
        self._agent_settings = agent_settings

    def enrich_site(
        self,
        *,
        api_model: ApiModel,
        page_plan: PagePlan,
        markdown_dir: Path,
    ) -> int:
        """Return the number of pages successfully enriched."""
        model = self._llm_provider.create_chat_model()
        modules = {m.qualified_name: m for m in api_model.modules}
        types = {t.qualified_name: t for m in api_model.modules for t in m.types}
        updated = 0

        for page in page_plan.pages:
            path = markdown_dir / page.relative_path
            if not path.is_file():
                continue
            draft = path.read_text(encoding="utf-8")
            context = self._page_context(page, modules, types)
            prompt = self._build_prompt(page, draft, context)
            try:
                response = model.invoke(
                    [
                        SystemMessage(content=_COMPACT_SYSTEM),
                        HumanMessage(content=prompt),
                    ]
                )
                content = self._message_text(response)
                markdown = self._normalize_output(content, draft, page)
                if markdown and markdown.strip() != draft.strip():
                    self._emitter.write_page(markdown_dir, page.relative_path, markdown)
                    updated += 1
                    logger.info("Compact writer updated %s", page.relative_path)
            except Exception as exc:
                logger.warning(
                    "Compact writer skipped %s (%s)",
                    page.relative_path,
                    exc,
                )
        return updated

    def _page_context(
        self,
        page: PlannedPage,
        modules: dict[str, ApiModule],
        types: dict[str, ApiType],
    ) -> str:
        limit = self._agent_settings.max_context_chars
        if page.kind is PageKind.TYPE and page.type_qualified_name:
            api_type = types.get(page.type_qualified_name)
            if api_type is not None:
                return self._truncate(api_type.model_dump_json(indent=2), limit)
        if page.kind is PageKind.MODULE and page.module_qualified_name:
            module = modules.get(page.module_qualified_name)
            if module is not None:
                # Drop nested method bodies of sibling types to save tokens.
                slim = module.model_copy(deep=True)
                for api_type in slim.types:
                    api_type.methods = api_type.methods[:8]
                    api_type.properties = api_type.properties[:8]
                return self._truncate(slim.model_dump_json(indent=2), limit)
        if page.kind is PageKind.LANGUAGE and page.language is not None:
            names = [
                m.qualified_name
                for m in modules.values()
                if m.language is page.language
            ]
            return self._truncate("\n".join(names), limit)
        if page.kind is PageKind.INDEX:
            lines = [f"- {m.language.value}: {m.qualified_name}" for m in modules.values()]
            return self._truncate("\n".join(lines), limit)
        return ""

    def _build_prompt(self, page: PlannedPage, draft: str, context: str) -> str:
        draft_cap = min(len(draft), self._agent_settings.max_context_chars)
        return (
            f"Improve this API reference page ({page.kind.value}: {page.title}).\n"
            "Add a short summary where helpful. Keep links and front matter.\n\n"
            f"## Symbol facts\n{context or '(none)'}\n\n"
            f"## Current Markdown\n{draft[:draft_cap]}\n"
        )

    @staticmethod
    def _truncate(text: str, limit: int) -> str:
        if len(text) <= limit:
            return text
        return text[: limit - 20] + "\n...[truncated]..."

    @staticmethod
    def _message_text(response: object) -> str:
        content = getattr(response, "content", "")
        if isinstance(content, str):
            text = content
        elif isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                elif isinstance(item, dict) and item.get("type") == "text":
                    parts.append(str(item.get("text", "")))
            text = "".join(parts)
        else:
            text = str(content or "")
        # Some local "thinking" models put prose in additional_kwargs.
        if not text.strip():
            extra = getattr(response, "additional_kwargs", None) or {}
            reasoning = extra.get("reasoning_content") or extra.get("reasoning")
            if isinstance(reasoning, str):
                text = reasoning
        return text.strip()

    @staticmethod
    def _normalize_output(content: str, draft: str, page: PlannedPage) -> str | None:
        if not content:
            return None
        text = content.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:markdown|md)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text).strip()
        if not _FRONT_MATTER_RE.search(text):
            # Preserve original front matter if the model dropped it.
            match = _FRONT_MATTER_RE.search(draft)
            if match:
                text = match.group(0) + text.lstrip()
            else:
                text = f"---\ntitle: {page.title}\norder: {page.order}\n---\n\n{text}"
        if "# " not in text:
            return None
        return text if text.endswith("\n") else text + "\n"
