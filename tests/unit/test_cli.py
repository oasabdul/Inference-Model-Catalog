"""CLI tests with Typer's CliRunner; no external services."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from inference_model_catalog.cli import app
from inference_model_catalog.constants import (
    QUANTIZATION_VALUES,
    RUNTIME_ENGINE_VALUES,
    VALIDATION_STATUS_VALUES,
)
from inference_model_catalog.schema import validate_instance


def _json(output: str) -> dict[str, Any]:
    return json.loads(output)


def test_version(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(
        app, ["--catalog", str(seed_catalog_path), "version"]
    )
    assert result.exit_code == 0
    assert "model-catalog 0.1.0" in result.output


def test_help_lists_commands(runner: Any) -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in (
        "list",
        "search",
        "show",
        "validate",
        "stats",
        "export",
        "index",
        "serve",
        "demo",
    ):
        assert command in result.output


def test_list_json(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(
        app, ["--catalog", str(seed_catalog_path), "list", "--json"]
    )
    assert result.exit_code == 0
    payload = _json(result.output)
    assert payload["count"] == 6
    assert any(item["id"] == "google/gemma-2-9b-it@main" for item in payload["items"])


def test_list_table(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(app, ["--catalog", str(seed_catalog_path), "list"])
    assert result.exit_code == 0
    assert "Models (6)" in result.output
    assert "Qwen/Qwen2.5-7B-Instruct@main" in result.output


def test_search_json(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--catalog",
            str(seed_catalog_path),
            "search",
            "--model",
            "qwen",
            "--runtime",
            "sglang",
            "--json",
        ],
    )
    assert result.exit_code == 0
    payload = _json(result.output)
    assert payload["count"] == 1
    assert payload["items"][0]["recipe_id"] == "qwen2.5-coder-7b-sglang-2x-rtx-4090"
    assert payload["filters"]["runtime"] == "sglang"


def test_search_help_lists_allowed_filter_values(runner: Any) -> None:
    result = runner.invoke(app, ["search", "--help"])
    assert result.exit_code == 0
    for value in (
        *RUNTIME_ENGINE_VALUES,
        *QUANTIZATION_VALUES,
        *VALIDATION_STATUS_VALUES,
    ):
        assert value in result.output
    assert "Case-insensitive substring" in result.output
    assert "deployment.max_model_len" in result.output


def test_search_no_results(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--catalog",
            str(seed_catalog_path),
            "search",
            "--gpu",
            "mi300x",
        ],
    )
    assert result.exit_code == 0
    assert "No recipes matched." in result.output


def test_search_invalid_choice_exits_2(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--catalog",
            str(seed_catalog_path),
            "search",
            "--runtime",
            "not-a-runtime",
        ],
    )
    assert result.exit_code == 2
    assert "must be one of" in result.output


def test_show_json(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--catalog",
            str(seed_catalog_path),
            "show",
            "Qwen/Qwen2.5-7B-Instruct@main",
            "--json",
        ],
    )
    assert result.exit_code == 0
    payload = _json(result.output)
    assert payload["model"]["recipe_count"] == 1
    assert payload["record"]["kind"] == "Model"
    assert payload["recipes"][0]["measured_performance"] is False


def test_show_missing_model(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(
        app,
        ["--catalog", str(seed_catalog_path), "show", "Qwen/Nope@main"],
    )
    assert result.exit_code == 1
    assert "model not found" in result.output


def test_validate_text(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(app, ["--catalog", str(seed_catalog_path), "validate"])
    assert result.exit_code == 0
    assert "Catalogue is valid." in result.output
    assert "Models: 6" in result.output


def test_validate_json(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(
        app, ["--catalog", str(seed_catalog_path), "validate", "--json"]
    )
    assert result.exit_code == 0
    payload = _json(result.output)
    assert payload["valid"] is True
    assert payload["files_checked"] == 11
    assert payload["errors"] == []


def test_validate_invalid_catalogue(
    runner: Any,
    tmp_path: Path,
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
) -> None:
    root = write_catalog(
        models=[make_model()],
        recipes=[make_recipe(model_id="missing/Model@main")],
    )
    result = runner.invoke(app, ["--catalog", str(root), "validate", "--json"])
    assert result.exit_code == 1
    payload = _json(result.output)
    assert payload["valid"] is False
    assert any(error["code"] == "recipe_model_not_found" for error in payload["errors"])


def test_validate_standalone_file(
    runner: Any, tmp_path: Path, make_recipe: Callable[..., dict[str, Any]]
) -> None:
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(make_recipe(), sort_keys=False), encoding="utf-8")
    result = runner.invoke(app, ["validate", str(path), "--json"])
    assert result.exit_code == 0
    payload = _json(result.output)
    assert payload["scope"] == "standalone"
    assert payload["warnings"][0]["code"] == "cross_file_checks_skipped"


def test_export_yaml(runner: Any, seed_catalog_path: Path, tmp_path: Path) -> None:
    output = tmp_path / "export.yaml"
    result = runner.invoke(
        app,
        [
            "--catalog",
            str(seed_catalog_path),
            "export",
            "--format",
            "yaml",
            "--output",
            str(output),
        ],
    )
    assert result.exit_code == 0
    data = yaml.safe_load(output.read_text(encoding="utf-8"))
    assert data["kind"] == "CatalogExport"
    assert data["metadata"]["counts"]["models"] == 6
    assert len(data["spec"]["recipes"]) == 4


def test_export_json_to_stdout(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--catalog",
            str(seed_catalog_path),
            "export",
            "--format",
            "json",
            "--output",
            "-",
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["kind"] == "CatalogExport"
    assert len(payload["spec"]["models"]) == 6


def test_export_invalid_format(runner: Any, seed_catalog_path: Path, tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--catalog",
            str(seed_catalog_path),
            "export",
            "--format",
            "xml",
            "--output",
            str(tmp_path / "out.xml"),
        ],
    )
    assert result.exit_code == 2
    assert "must be yaml or json" in result.output


def test_index_command(runner: Any, seed_catalog_path: Path, tmp_path: Path) -> None:
    database = tmp_path / "catalog.sqlite3"
    result = runner.invoke(
        app,
        [
            "--catalog",
            str(seed_catalog_path),
            "index",
            "--database",
            str(database),
        ],
    )
    assert result.exit_code == 0
    assert database.is_file()
    assert "Indexed 6 models" in result.output


def test_new_recipe_to_file(
    runner: Any, seed_catalog_path: Path, tmp_path: Path
) -> None:
    output = tmp_path / "new-recipe.yaml"
    result = runner.invoke(
        app,
        [
            "--catalog",
            str(seed_catalog_path),
            "new-recipe",
            "--model",
            "Qwen/Qwen2.5-7B-Instruct@main",
            "--output",
            str(output),
        ],
    )
    assert result.exit_code == 0
    assert output.is_file()
    record = yaml.safe_load(output.read_text(encoding="utf-8"))
    assert record["metadata"]["model"] == "Qwen/Qwen2.5-7B-Instruct@main"
    assert record["spec"]["validation"]["status"] == "untested"
    assert record["spec"]["validation"]["evidence"] is None
    assert record["spec"]["performance_references"] == []
    assert validate_instance("DeploymentRecipe", record) == []


def test_new_recipe_to_stdout(
    runner: Any, seed_catalog_path: Path
) -> None:
    result = runner.invoke(
        app,
        [
            "--catalog",
            str(seed_catalog_path),
            "new-recipe",
            "--model",
            "Qwen/Qwen2.5-7B-Instruct@main",
        ],
    )
    assert result.exit_code == 0
    record = yaml.safe_load(result.output)
    assert record["spec"]["validation"]["status"] == "untested"


def test_new_recipe_unknown_model(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--catalog",
            str(seed_catalog_path),
            "new-recipe",
            "--model",
            "missing/Model@main",
        ],
    )
    assert result.exit_code == 1
    assert "model not found" in result.output


def test_new_recipe_refuses_overwrite(
    runner: Any, seed_catalog_path: Path, tmp_path: Path
) -> None:
    output = tmp_path / "recipe.yaml"
    output.write_text("existing", encoding="utf-8")
    args = [
        "--catalog",
        str(seed_catalog_path),
        "new-recipe",
        "--model",
        "Qwen/Qwen2.5-7B-Instruct@main",
        "--output",
        str(output),
    ]
    result = runner.invoke(app, args)
    assert result.exit_code == 1
    assert "already exists" in result.output
    forced = runner.invoke(app, [*args, "--force"])
    assert forced.exit_code == 0


def test_demo(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(app, ["--catalog", str(seed_catalog_path), "demo"])
    assert result.exit_code == 0
    assert "models: 6" in result.output
    assert "confirmed_tested: 0" in result.output
    assert "measured=0" in result.output
    assert "Demo complete" in result.output


def test_catalog_env_var(runner: Any, seed_catalog_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setenv("CATALOG_DIR", str(seed_catalog_path))
    result = runner.invoke(app, ["list", "--json"])
    assert result.exit_code == 0
    assert _json(result.output)["count"] == 6


def test_missing_catalog_directory(runner: Any, tmp_path: Path) -> None:
    result = runner.invoke(
        app, ["--catalog", str(tmp_path / "missing"), "list", "--json"]
    )
    assert result.exit_code == 1
    assert "does not exist" in result.output