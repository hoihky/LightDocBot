from __future__ import annotations

from pathlib import Path

from lightdocbot.infrastructure.config_loader import load_settings, project_root


def test_default_config_has_no_absolute_user_paths(repo_root: Path) -> None:
    text = (repo_root / "config" / "default.yaml").read_text(encoding="utf-8")
    assert "/Users/" not in text
    assert "Desktop/" not in text
    assert "api_key: local-unused" not in text
    assert "9931" not in text


def test_load_settings_merges_local_relative_mdweb(repo_root: Path) -> None:
    settings = load_settings()
    assert project_root() == repo_root
    # local.yaml uses ../MDWeb/... which resolves against the project root at runtime.
    cli = Path(settings.mdweb.cli_path)
    assert cli.is_absolute()
    assert cli.name == "mdweb"
    assert "MDWeb" in cli.parts
    assert settings.llm.local.model != "local-model"


def test_local_yaml_example_is_relative(repo_root: Path) -> None:
    text = (repo_root / "config" / "local.yaml.example").read_text(encoding="utf-8")
    assert "/Users/" not in text
    assert "../MDWeb/" in text
