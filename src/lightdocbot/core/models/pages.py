"""Models for planned Markdown documentation pages."""

from __future__ import annotations

from pydantic import BaseModel, Field

from lightdocbot.core.enums import Language, PageKind


class PlannedPage(BaseModel):
    """One Markdown page the writer should produce."""

    page_id: str
    kind: PageKind
    title: str
    relative_path: str
    order: int = 0
    language: Language | None = None
    module_qualified_name: str | None = None
    type_qualified_name: str | None = None
    outline: list[str] = Field(default_factory=list)
    symbol_refs: list[str] = Field(default_factory=list)


class PagePlan(BaseModel):
    """Full set of pages for an API reference site."""

    pages: list[PlannedPage] = Field(default_factory=list)
    site_title: str = "API Reference"

    def by_id(self, page_id: str) -> PlannedPage | None:
        for page in self.pages:
            if page.page_id == page_id:
                return page
        return None
