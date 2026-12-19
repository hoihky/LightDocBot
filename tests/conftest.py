"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLES = REPO_ROOT / "samples"


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture
def python_toy() -> Path:
    return SAMPLES / "python_toy"


@pytest.fixture
def csharp_toy() -> Path:
    return SAMPLES / "csharp_toy"


@pytest.fixture
def cpp_toy() -> Path:
    return SAMPLES / "cpp_toy"
