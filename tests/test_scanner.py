from __future__ import annotations

from pathlib import Path

from lightdocbot.core.enums import Language
from lightdocbot.infrastructure.scanning.project_scanner import ProjectScanner


def test_scan_python_toy(python_toy: Path) -> None:
    result = ProjectScanner().scan(python_toy)
    assert result.file_count >= 2
    assert Language.PYTHON in result.languages
    assert any(f.relative_path.endswith("ops.py") for f in result.files)


def test_scan_excludes_venv(tmp_path: Path) -> None:
    (tmp_path / "keep.py").write_text("x = 1\n", encoding="utf-8")
    venv = tmp_path / ".venv" / "lib"
    venv.mkdir(parents=True)
    (venv / "ignored.py").write_text("y = 2\n", encoding="utf-8")

    result = ProjectScanner().scan(tmp_path)
    assert result.file_count == 1
    assert result.files[0].relative_path == "keep.py"
