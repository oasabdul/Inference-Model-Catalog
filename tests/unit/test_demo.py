"""Offline demo tests, including a blocked network socket."""

from __future__ import annotations

import io
import socket
from pathlib import Path
from typing import Any

from rich.console import Console

from inference_model_catalog.cli import app
from inference_model_catalog.demo import run_demo


def test_demo_with_blocked_network(
    runner: Any, seed_catalog_path: Path, monkeypatch: Any
) -> None:
    def blocked(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("demo attempted a network connection")

    monkeypatch.setattr(socket, "create_connection", blocked)
    result = runner.invoke(app, ["--catalog", str(seed_catalog_path), "demo"])
    assert result.exit_code == 0, result.output
    assert "models: 6, recipes: 4" in result.output
    assert "measured=0, estimated=0" in result.output
    assert "validation.status=untested" in result.output
    assert "Demo complete" in result.output
    assert "StarletteDeprecationWarning" not in result.output


def test_demo_returns_summary(seed_catalog_path: Path) -> None:
    buffer = io.StringIO()
    console = Console(file=buffer, highlight=False, markup=False, width=120)
    summary = run_demo(seed_catalog_path, console=console)
    assert summary["counts"] == {
        "models": 6,
        "recipes": 4,
        "performance_references": 1,
    }
    assert summary["measured_performance_references"] == 0
    assert summary["qwen_search_results"] == 2
    assert summary["rtx_4090_search_results"] == 1
    assert summary["export_kind"] == "CatalogExport"
    assert "Demo complete" in buffer.getvalue()