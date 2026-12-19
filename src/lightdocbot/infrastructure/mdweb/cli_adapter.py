"""Adapter that invokes the MDWeb CLI via subprocess."""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

from lightdocbot.core.models.config import MdWebSettings
from lightdocbot.core.ports.mdweb import ISiteGenerator

logger = logging.getLogger(__name__)


class MdWebCliAdapter(ISiteGenerator):
    """Runs ``mdweb --source … --output …`` to produce a static HTML site."""

    def __init__(self, settings: MdWebSettings) -> None:
        self._settings = settings

    def _resolve_cli(self) -> Path:
        configured = Path(self._settings.cli_path)
        if configured.exists():
            return configured
        # Allow a bare command name from PATH (portable default: "mdweb").
        which = shutil.which(str(configured))
        if which:
            return Path(which)
        raise FileNotFoundError(
            "MDWeb CLI not found at "
            f"'{configured}'. Set a repo-relative path in config/local.yaml "
            "(see config/local.yaml.example), put `mdweb` on PATH, or set "
            "LIGHTDOCBOT_MDWEB_CLI."
        )

    def generate(
        self,
        source_dir: Path,
        output_dir: Path,
        *,
        title: str | None = None,
    ) -> Path:
        cli = self._resolve_cli()
        if not source_dir.is_dir():
            raise FileNotFoundError(f"Markdown source directory not found: {source_dir}")

        output_dir.mkdir(parents=True, exist_ok=True)
        site_title = title or self._settings.site_title

        command = [
            str(cli),
            "--source",
            str(source_dir.resolve()),
            "--output",
            str(output_dir.resolve()),
            "--title",
            site_title,
        ]
        if self._settings.theme_path is not None:
            theme = Path(self._settings.theme_path)
            if theme.exists():
                command.extend(["--theme", str(theme.resolve())])
        if self._settings.footer:
            command.extend(["--footer", self._settings.footer])

        logger.info("Invoking MDWeb: %s", " ".join(command))
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=False,
                timeout=120,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"MDWeb timed out after 120s. Command: {' '.join(command)}"
            ) from exc
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "").strip()
            raise RuntimeError(
                f"MDWeb failed with exit code {completed.returncode}: {detail}"
            )
        if completed.stdout:
            logger.debug(completed.stdout)
        return output_dir.resolve()
