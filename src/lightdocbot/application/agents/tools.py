"""Tool functions exposed to the deepagents documentation writer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from lightdocbot.core.models.api import ApiModel
from lightdocbot.core.models.pages import PagePlan
from lightdocbot.core.ports.markdown import IMarkdownEmitter


class DocumentationToolset:
    """Stateful tool bag bound to one documentation job."""

    def __init__(
        self,
        *,
        api_model: ApiModel,
        page_plan: PagePlan,
        markdown_dir: Path,
        emitter: IMarkdownEmitter,
    ) -> None:
        self._api_model = api_model
        self._page_plan = page_plan
        self._markdown_dir = markdown_dir
        self._emitter = emitter

    def as_langchain_tools(self) -> list[Any]:
        """Return LangChain StructuredTool / @tool callables."""
        from langchain_core.tools import StructuredTool

        return [
            StructuredTool.from_function(
                func=self.list_modules,
                name="list_modules",
                description="List modules/namespaces in the API model.",
            ),
            StructuredTool.from_function(
                func=self.get_symbol,
                name="get_symbol",
                description=(
                    "Get JSON details for a module or type by qualified name."
                ),
            ),
            StructuredTool.from_function(
                func=self.list_planned_pages,
                name="list_planned_pages",
                description="List planned Markdown pages to write.",
            ),
            StructuredTool.from_function(
                func=self.read_page,
                name="read_page",
                description="Read an existing Markdown page by relative path.",
            ),
            StructuredTool.from_function(
                func=self.write_page,
                name="write_page",
                description=(
                    "Write Markdown content to a relative path under the docs folder."
                ),
            ),
        ]

    def list_modules(self) -> str:
        payload = [
            {
                "qualified_name": module.qualified_name,
                "language": module.language.value,
                "type_count": len(module.types),
                "function_count": len(module.functions),
            }
            for module in self._api_model.modules
        ]
        return json.dumps(payload, indent=2)

    def get_symbol(self, qualified_name: str) -> str:
        module = self._api_model.find_module(qualified_name)
        if module is not None:
            return module.model_dump_json(indent=2)
        api_type = self._api_model.find_type(qualified_name)
        if api_type is not None:
            return api_type.model_dump_json(indent=2)
        return json.dumps({"error": f"Symbol not found: {qualified_name}"})

    def list_planned_pages(self) -> str:
        payload = [
            {
                "page_id": page.page_id,
                "kind": page.kind.value,
                "title": page.title,
                "relative_path": page.relative_path,
                "module_qualified_name": page.module_qualified_name,
                "type_qualified_name": page.type_qualified_name,
                "outline": page.outline,
            }
            for page in self._page_plan.pages
        ]
        return json.dumps(payload, indent=2)

    def read_page(self, relative_path: str) -> str:
        path = self._markdown_dir / relative_path
        if not path.is_file():
            return json.dumps({"error": f"Page not found: {relative_path}"})
        return path.read_text(encoding="utf-8")

    def write_page(self, relative_path: str, content: str) -> str:
        path = self._emitter.write_page(self._markdown_dir, relative_path, content)
        return json.dumps({"ok": True, "path": str(path)})
