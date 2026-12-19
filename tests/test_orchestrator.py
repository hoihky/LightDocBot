from __future__ import annotations

from pathlib import Path

from lightdocbot.composition.container import build_container
from lightdocbot.core.enums import JobStatus
from lightdocbot.core.models.job import DocJobRequest


def test_orchestrator_skip_llm_and_html(python_toy: Path, tmp_path: Path, repo_root: Path) -> None:
    container = build_container()
    md_dir = tmp_path / "markdown"
    result = container.orchestrator.run(
        DocJobRequest(
            source_root=python_toy,
            markdown_dir=md_dir,
            project_name="python_toy",
            skip_html=True,
            skip_llm=True,
        )
    )
    assert result.status is JobStatus.SUCCEEDED
    assert result.page_count > 0
    assert result.module_count > 0
    assert md_dir.joinpath("index.md").is_file()


def test_orchestrator_multi_language_tree(tmp_path: Path, repo_root: Path, python_toy: Path, csharp_toy: Path) -> None:
    mixed = tmp_path / "mixed"
    mixed.mkdir()
    # Copy minimal files by writing relative stubs pointing at real content via symlink if possible,
    # otherwise copy text.
    py_dir = mixed / "py"
    py_dir.mkdir()
    src = (python_toy / "calculator" / "ops.py").read_text(encoding="utf-8")
    (py_dir / "ops.py").write_text(src, encoding="utf-8")
    cs_src = (csharp_toy / "Calculator.cs").read_text(encoding="utf-8")
    (mixed / "Calculator.cs").write_text(cs_src, encoding="utf-8")

    container = build_container()
    result = container.orchestrator.run(
        DocJobRequest(
            source_root=mixed,
            markdown_dir=tmp_path / "md",
            skip_html=True,
            skip_llm=True,
            project_name="mixed",
        )
    )
    assert result.status is JobStatus.SUCCEEDED
    assert "python" in result.languages
    assert "csharp" in result.languages
