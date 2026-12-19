"""Builder that assembles an MDWeb-ready Markdown documentation site."""

from __future__ import annotations

from pathlib import Path

from lightdocbot.core.enums import PageKind
from lightdocbot.core.models.api import ApiFunction, ApiModel, ApiModule, ApiType
from lightdocbot.core.models.pages import PagePlan, PlannedPage
from lightdocbot.core.ports.markdown import IMarkdownEmitter


def _front_matter(title: str, order: int) -> str:
    return f"---\ntitle: {title}\norder: {order}\n---\n\n"


def _format_params(func: ApiFunction) -> str:
    if not func.parameters:
        return "_None_"
    rows = ["| Name | Type | Default |", "|---|---|---|"]
    for param in func.parameters:
        rows.append(
            f"| `{param.name}` | `{param.type_name or ''}` | "
            f"`{param.default_value or ''}` |"
        )
    return "\n".join(rows)


def _format_function(func: ApiFunction) -> str:
    parts = [f"### `{func.name}`", ""]
    if func.signature:
        parts.extend([f"```text\n{func.signature}\n```", ""])
    if func.doc:
        parts.extend([func.doc.strip(), ""])
    parts.extend(["**Parameters**", "", _format_params(func), ""])
    if func.return_type:
        parts.extend([f"**Returns:** `{func.return_type}`", ""])
    return "\n".join(parts)


def _format_type(api_type: ApiType) -> str:
    parts = [f"# {api_type.name}", ""]
    parts.append(f"**Kind:** `{api_type.kind.value}`  ")
    parts.append(f"**Qualified name:** `{api_type.qualified_name}`")
    parts.append("")
    if api_type.doc:
        parts.extend([api_type.doc.strip(), ""])
    if api_type.bases:
        parts.append("**Bases:** " + ", ".join(f"`{b}`" for b in api_type.bases))
        parts.append("")
    if api_type.properties:
        parts.extend(["## Properties", ""])
        for prop in api_type.properties:
            type_bit = f": `{prop.type_name}`" if prop.type_name else ""
            doc_bit = f" — {prop.doc}" if prop.doc else ""
            parts.append(f"- `{prop.name}`{type_bit}{doc_bit}")
        parts.append("")
    if api_type.methods:
        parts.extend(["## Members", ""])
        for method in api_type.methods:
            parts.append(_format_function(method))
    return "\n".join(parts).rstrip() + "\n"


def _format_module(module: ApiModule) -> str:
    parts = [f"# {module.name}", ""]
    parts.append(f"**Language:** `{module.language.value}`  ")
    parts.append(f"**Qualified name:** `{module.qualified_name}`")
    parts.append("")
    if module.doc:
        parts.extend([module.doc.strip(), ""])
    if module.types:
        parts.extend(["## Types", ""])
        for api_type in module.types:
            parts.append(f"- [{api_type.name}](./types/{api_type.name}.md)")
        parts.append("")
    if module.functions:
        parts.extend(["## Functions", ""])
        for func in module.functions:
            parts.append(_format_function(func))
    return "\n".join(parts).rstrip() + "\n"


class MarkdownSiteBuilder(IMarkdownEmitter):
    """Assembles Markdown folders with YAML front matter for MDWeb."""

    def emit_scaffold(self, plan: PagePlan, output_dir: Path) -> list[Path]:
        output_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for page in plan.pages:
            content = _front_matter(page.title, page.order)
            content += f"# {page.title}\n\n"
            content += "_This page will be filled by LightDocBot._\n"
            if page.outline:
                content += "\n## Outline\n\n"
                for item in page.outline:
                    content += f"- {item}\n"
            written.append(self.write_page(output_dir, page.relative_path, content))
        return written

    def write_page(self, output_dir: Path, relative_path: str, content: str) -> Path:
        target = output_dir / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return target

    def emit_deterministic(
        self,
        api_model: ApiModel,
        plan: PagePlan,
        output_dir: Path,
    ) -> list[Path]:
        """Generate signature-accurate Markdown without calling an LLM."""
        output_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        modules_by_qname = {m.qualified_name: m for m in api_model.modules}
        types_by_qname = {
            t.qualified_name: t for m in api_model.modules for t in m.types
        }

        for page in plan.pages:
            body = self._render_page(page, api_model, modules_by_qname, types_by_qname)
            content = _front_matter(page.title, page.order) + body
            written.append(self.write_page(output_dir, page.relative_path, content))
        return written

    def _render_page(
        self,
        page: PlannedPage,
        api_model: ApiModel,
        modules_by_qname: dict[str, ApiModule],
        types_by_qname: dict[str, ApiType],
    ) -> str:
        if page.kind is PageKind.INDEX:
            lines = [
                f"# {page.title}",
                "",
                f"API reference for **{api_model.project_name}**.",
                "",
                "## Languages",
                "",
            ]
            for language in api_model.languages:
                lines.append(f"- [{language.value}](./{language.value}/index.md)")
            lines.append("")
            lines.append("## Modules")
            lines.append("")
            for module in api_model.modules:
                lines.append(
                    f"- [`{module.qualified_name}`](./{module.language.value}/"
                    f"{self._safe_slug(module.qualified_name)}/index.md)"
                )
            return "\n".join(lines) + "\n"

        if page.kind is PageKind.LANGUAGE and page.language is not None:
            lines = [f"# {page.language.value.title()} API", ""]
            for module in api_model.modules:
                if module.language is page.language:
                    slug = self._safe_slug(module.qualified_name)
                    lines.append(f"- [`{module.qualified_name}`](./{slug}/index.md)")
            return "\n".join(lines) + "\n"

        if page.kind is PageKind.MODULE and page.module_qualified_name:
            module = modules_by_qname.get(page.module_qualified_name)
            if module is None:
                return f"# {page.title}\n\n_Module not found._\n"
            return _format_module(module)

        if page.kind is PageKind.TYPE and page.type_qualified_name:
            api_type = types_by_qname.get(page.type_qualified_name)
            if api_type is None:
                return f"# {page.title}\n\n_Type not found._\n"
            return _format_type(api_type)

        return f"# {page.title}\n"

    @staticmethod
    def _safe_slug(value: str) -> str:
        return (
            value.replace("::", ".")
            .replace("/", ".")
            .replace("\\", ".")
            .replace(" ", "_")
        )
