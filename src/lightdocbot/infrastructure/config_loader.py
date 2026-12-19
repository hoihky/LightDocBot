"""Load AppSettings from YAML with portable defaults and local overrides."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

from lightdocbot.core.models.config import AppSettings


def project_root() -> Path:
    """LightDocBot repository root (contains ``config/`` and ``pyproject.toml``)."""
    here = Path(__file__).resolve()
    # src/lightdocbot/infrastructure/config_loader.py → repo root is parents[3]
    candidate = here.parents[3]
    if (candidate / "pyproject.toml").is_file():
        return candidate
    cwd = Path.cwd()
    if (cwd / "pyproject.toml").is_file():
        return cwd
    return candidate


def default_config_path() -> Path:
    return project_root() / "config" / "default.yaml"


def local_config_path() -> Path:
    return project_root() / "config" / "local.yaml"


def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = dict(base)
    for key, value in overlay.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle) or {}
    if not isinstance(loaded, dict):
        raise ValueError(f"Config root must be a mapping: {path}")
    return loaded


def _resolve_path(value: Path | str | None, *, root: Path) -> Path | None:
    if value is None:
        return None
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    # Prefer PATH-style bare command names (e.g. "mdweb") without resolving.
    if path.parent == Path(".") and path.suffix == "" and "/" not in str(value) and "\\" not in str(value):
        return path
    return (root / path).resolve()


def _apply_env_overrides(raw: dict[str, Any]) -> dict[str, Any]:
    """Optional environment overrides for secrets and machine paths."""
    data = _deep_merge({}, raw)

    llm = data.setdefault("llm", {})
    local = llm.setdefault("local", {})
    cloud = llm.setdefault("cloud", {})
    mdweb = data.setdefault("mdweb", {})

    if os.environ.get("LIGHTDOCBOT_LLM_BASE_URL"):
        local["base_url"] = os.environ["LIGHTDOCBOT_LLM_BASE_URL"]
    if os.environ.get("LIGHTDOCBOT_LLM_MODEL"):
        local["model"] = os.environ["LIGHTDOCBOT_LLM_MODEL"]
    if os.environ.get("LIGHTDOCBOT_MDWEB_CLI"):
        mdweb["cli_path"] = os.environ["LIGHTDOCBOT_MDWEB_CLI"]
    if os.environ.get("LIGHTDOCBOT_MDWEB_THEME"):
        mdweb["theme_path"] = os.environ["LIGHTDOCBOT_MDWEB_THEME"]

    # Never keep empty-string secrets from YAML; env wins via api_key_env.
    for endpoint in (local, cloud):
        if endpoint.get("api_key") in ("", "null", "None"):
            endpoint["api_key"] = None

    return data


def _resolve_settings_paths(settings: AppSettings, *, root: Path) -> AppSettings:
    mdweb = settings.mdweb.model_copy(
        update={
            "cli_path": _resolve_path(settings.mdweb.cli_path, root=root) or Path("mdweb"),
            "theme_path": _resolve_path(settings.mdweb.theme_path, root=root),
        }
    )
    output = settings.output.model_copy(
        update={
            "markdown_dir": _resolve_path(settings.output.markdown_dir, root=root)
            or settings.output.markdown_dir,
            "html_dir": _resolve_path(settings.output.html_dir, root=root)
            or settings.output.html_dir,
        }
    )
    return settings.model_copy(update={"mdweb": mdweb, "output": output})


def load_settings(config_path: Path | None = None) -> AppSettings:
    """Load settings from default.yaml, then local.yaml, then optional override path.

    Also loads ``.env`` from the project root if present (never committed).
    """
    root = project_root()
    load_dotenv(root / ".env", override=False)

    # Merge order (later wins): default → optional --config → local → env.
    # local.yaml stays last among files so machine secrets/paths are never
    # overwritten by a committed or shared config file.
    raw = _load_yaml(default_config_path())
    if config_path is not None:
        raw = _deep_merge(raw, _load_yaml(Path(config_path)))
    raw = _deep_merge(raw, _load_yaml(local_config_path()))

    raw = _apply_env_overrides(raw)
    if not raw:
        return AppSettings()

    settings = AppSettings.model_validate(raw)
    return _resolve_settings_paths(settings, root=root)
