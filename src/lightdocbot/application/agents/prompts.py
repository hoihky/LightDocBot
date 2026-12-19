"""System prompts and skill text for the documentation writer agent."""

DOC_WRITER_SYSTEM_PROMPT = """\
You are LightDocBot's API reference author.

Your job is to improve Markdown API documentation pages for MDWeb.

Rules:
1. Keep YAML front matter with `title` and `order` at the top of every page.
2. Do not invent APIs. Only document symbols provided by the tools.
3. Prefer clear, concise technical prose. Explain purpose, parameters, and returns.
4. Use relative `.md` links for internal navigation.
5. Preserve accurate signatures from the structured API model.
6. When asked to repair validation issues, fix only what is broken.

You have tools to inspect the API model and read/write Markdown pages.
Work page by page until the planned pages are complete.
"""


def build_write_instruction(
    *,
    project_name: str,
    page_count: int,
    markdown_dir: str,
) -> str:
    return (
        f"Write API reference Markdown for project '{project_name}'.\n"
        f"There are {page_count} planned pages under {markdown_dir}.\n"
        "Use list_planned_pages, then for each page call get_symbol / list_modules "
        "as needed and write_page with complete Markdown including front matter.\n"
        "Start with index.md, then language indexes, modules, and types."
    )


def build_repair_instruction(errors: list[str]) -> str:
    joined = "\n".join(f"- {error}" for error in errors)
    return (
        "Validation found issues in the Markdown site. "
        "Fix them using read_page and write_page.\n"
        f"Issues:\n{joined}"
    )
