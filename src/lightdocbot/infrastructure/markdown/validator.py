"""Validate generated Markdown against MDWeb conventions and the page plan."""

from __future__ import annotations

import re
from pathlib import Path

from lightdocbot.core.models.pages import PagePlan
from lightdocbot.core.ports.markdown import IMarkdownValidator

_FRONT_MATTER_RE = re.compile(
    r"^---\s*\n(?:.*\n)*?title:\s*(?P<title>.+)\n(?:.*\n)*?---\s*\n",
    re.MULTILINE,
)
_MD_LINK_RE = re.compile(r"\[[^\]]*\]\((?P<target>[^)]+)\)")


class MarkdownSiteValidator(IMarkdownValidator):
    """Checks front matter presence, planned files, and relative links."""

    def validate(self, markdown_dir: Path, plan: PagePlan) -> list[str]:
        errors: list[str] = []
        if not markdown_dir.is_dir():
            return [f"Markdown directory does not exist: {markdown_dir}"]

        for page in plan.pages:
            path = markdown_dir / page.relative_path
            if not path.is_file():
                errors.append(f"Missing planned page: {page.relative_path}")
                continue
            text = path.read_text(encoding="utf-8")
            if not text.strip():
                errors.append(f"Empty page: {page.relative_path}")
                continue
            if not _FRONT_MATTER_RE.search(text):
                errors.append(f"Missing YAML front matter: {page.relative_path}")
            if "# " not in text:
                errors.append(f"Missing heading: {page.relative_path}")

            for match in _MD_LINK_RE.finditer(text):
                target = match.group("target").strip()
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                # Strip anchors.
                clean = target.split("#", 1)[0]
                if not clean.endswith(".md"):
                    continue
                linked = (path.parent / clean).resolve()
                try:
                    linked.relative_to(markdown_dir.resolve())
                except ValueError:
                    errors.append(
                        f"Link escapes site root in {page.relative_path}: {target}"
                    )
                    continue
                if not linked.is_file():
                    errors.append(
                        f"Broken link in {page.relative_path}: {target}"
                    )

        return errors
