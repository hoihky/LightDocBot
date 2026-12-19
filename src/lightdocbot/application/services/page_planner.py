"""Plan the Markdown site layout from an ApiModel."""

from __future__ import annotations

from lightdocbot.core.enums import PageKind
from lightdocbot.core.models.api import ApiModel
from lightdocbot.core.models.pages import PagePlan, PlannedPage


def _safe_slug(value: str) -> str:
    return (
        value.replace("::", ".")
        .replace("/", ".")
        .replace("\\", ".")
        .replace(" ", "_")
    )


class PagePlanner:
    """Decide which Markdown pages to generate (Builder collaborator)."""

    def plan(self, api_model: ApiModel, site_title: str | None = None) -> PagePlan:
        title = site_title or f"{api_model.project_name} API Reference"
        pages: list[PlannedPage] = []
        order = 0

        pages.append(
            PlannedPage(
                page_id="index",
                kind=PageKind.INDEX,
                title=title,
                relative_path="index.md",
                order=order,
                outline=["Overview", "Languages", "Modules"],
            )
        )
        order += 1

        for language in api_model.languages:
            lang_id = f"lang:{language.value}"
            pages.append(
                PlannedPage(
                    page_id=lang_id,
                    kind=PageKind.LANGUAGE,
                    title=f"{language.value.title()} API",
                    relative_path=f"{language.value}/index.md",
                    order=order,
                    language=language,
                )
            )
            order += 1

            lang_modules = [m for m in api_model.modules if m.language is language]
            for module in lang_modules:
                slug = _safe_slug(module.qualified_name)
                module_id = f"module:{module.qualified_name}"
                pages.append(
                    PlannedPage(
                        page_id=module_id,
                        kind=PageKind.MODULE,
                        title=module.name,
                        relative_path=f"{language.value}/{slug}/index.md",
                        order=order,
                        language=language,
                        module_qualified_name=module.qualified_name,
                        outline=["Types", "Functions"],
                        symbol_refs=[module.qualified_name],
                    )
                )
                order += 1

                for api_type in module.types:
                    type_id = f"type:{api_type.qualified_name}"
                    pages.append(
                        PlannedPage(
                            page_id=type_id,
                            kind=PageKind.TYPE,
                            title=api_type.name,
                            relative_path=f"{language.value}/{slug}/types/{api_type.name}.md",
                            order=order,
                            language=language,
                            module_qualified_name=module.qualified_name,
                            type_qualified_name=api_type.qualified_name,
                            outline=["Summary", "Properties", "Members"],
                            symbol_refs=[api_type.qualified_name],
                        )
                    )
                    order += 1

        return PagePlan(pages=pages, site_title=title)
