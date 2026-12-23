"""Guard repo content against machine-local privacy leaks."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

# Concrete home absolute paths (with a path segment after the prefix).
_HOME_ABS = re.compile(
    r"(?:"
    r"/Users/[A-Za-z0-9._-]+/"  # macOS/Linux home file path
    r"|/home/[A-Za-z0-9._-]+/"  # Linux home file path
    r"|C:\\\\Users\\\\[A-Za-z0-9._-]+\\\\"  # Windows home path in text
    r"|C:/Users/[A-Za-z0-9._-]+/"
    r")"
)

# Live-looking API key / token shapes (not short placeholders).
_LIVE_SECRET = re.compile(
    r"(?:"
    r"sk-[A-Za-z0-9]{20,}"
    r"|ghp_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|xai-[A-Za-z0-9]{20,}"
    r"|Bearer\s+[A-Za-z0-9\-._~+/]{20,}=*"
    r")"
)

_SKIP_DIR_NAMES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "htmlcov",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "vendor",
    "docs_out",
    "_mdweb_stage",
}

_SCAN_SUFFIXES = {
    ".md",
    ".py",
    ".yml",
    ".yaml",
    ".sh",
    ".toml",
    ".txt",
    ".example",
    ".html",
    ".css",
    ".js",
    ".json",
}


def _iter_scan_files(repo_root: Path) -> list[Path]:
    files: list[Path] = []
    for path in repo_root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in _SKIP_DIR_NAMES for part in path.parts):
            continue
        # Skip minified vendor assets copied by MDWeb.
        if "vendor" in path.parts:
            continue
        if path.suffix.lower() not in _SCAN_SUFFIXES and path.name not in {
            "Dockerfile",
            "Makefile",
            ".env.example",
        }:
            continue
        # local.yaml / .env are gitignored machine files — still fail if present with leaks
        files.append(path)
    return files


def test_no_absolute_home_file_paths(repo_root: Path) -> None:
    offenders: list[str] = []
    for path in _iter_scan_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in _HOME_ABS.finditer(text):
            offenders.append(f"{path.relative_to(repo_root)}: {match.group(0)}")
    assert not offenders, "absolute home paths found:\n" + "\n".join(offenders[:50])


def test_no_live_looking_secrets(repo_root: Path) -> None:
    offenders: list[str] = []
    for path in _iter_scan_files(repo_root):
        # Skip this test file's own pattern strings.
        if path.name == "test_book_privacy.py":
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in _LIVE_SECRET.finditer(text):
            offenders.append(f"{path.relative_to(repo_root)}: {match.group(0)[:24]}…")
    assert not offenders, "possible live secrets found:\n" + "\n".join(offenders[:50])


def test_no_project_username_leak(repo_root: Path) -> None:
    """Guard against a known local username ever re-entering the tree."""
    # Split so this test file does not contain the literal as one token for scanners.
    needle = "raine" + "chen"
    offenders: list[str] = []
    for path in _iter_scan_files(repo_root):
        if path.name == "test_book_privacy.py":
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if needle in text:
            offenders.append(str(path.relative_to(repo_root)))
    assert not offenders, f"username leak found in:\n" + "\n".join(offenders)


def test_committed_config_has_null_api_keys(repo_root: Path) -> None:
    for rel in ("config/default.yaml", "config/local.yaml.example"):
        text = (repo_root / rel).read_text(encoding="utf-8")
        assert "api_key: null" in text
        assert re.search(r"api_key:\s*['\"]?sk-", text) is None
        assert "/Users/" not in text
        assert "Desktop/" not in text
