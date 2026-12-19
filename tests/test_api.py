from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from lightdocbot.api.app import create_app
from lightdocbot.composition.container import build_container


def test_health_and_generate(python_toy: Path, tmp_path: Path, repo_root: Path) -> None:
    container = build_container()
    client = TestClient(create_app(container))

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    config = client.get("/config")
    assert config.status_code == 200
    assert config.json()["llm_mode"] == "local"

    response = client.post(
        "/generate",
        json={
            "source_root": str(python_toy),
            "markdown_dir": str(tmp_path / "md"),
            "skip_html": True,
            "skip_llm": True,
            "project_name": "python_toy",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["page_count"] > 0
