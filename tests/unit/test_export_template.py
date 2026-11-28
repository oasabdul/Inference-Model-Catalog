"""Export and recipe-template generation tests."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from inference_model_catalog.errors import RecordNotFoundError
from inference_model_catalog.export import build_export, dump_export, write_export
from inference_model_catalog.loader import Catalog, load_catalog
from inference_model_catalog.schema import validate_instance
from inference_model_catalog.template import generate_recipe_template, unique_recipe_id
from inference_model_catalog.validation import validate_catalog


def test_export_envelope_is_sorted(seed_catalog: Catalog) -> None:
    export = build_export(seed_catalog, exported_at="2026-01-01T00:00:00Z")
    assert export["apiVersion"] == "pai/v1"
    assert export["kind"] == "CatalogExport"
    assert export["metadata"]["exported_at"] == "2026-01-01T00:00:00Z"
    assert export["metadata"]["counts"] == {
        "models": 6,
        "recipes": 4,
        "performance_references": 1,
    }
    model_ids = [item["metadata"]["id"] for item in export["spec"]["models"]]
    recipe_ids = [item["metadata"]["id"] for item in export["spec"]["recipes"]]
    assert model_ids == sorted(model_ids)
    assert recipe_ids == sorted(recipe_ids)


@pytest.mark.parametrize("export_format", ["yaml", "json"])
def test_export_roundtrip_and_schema(
    seed_catalog: Catalog, export_format: str
) -> None:
    text = dump_export(
        build_export(seed_catalog, exported_at="2026-01-01T00:00:00Z"), export_format
    )
    if export_format == "json":
        parsed = json.loads(text)
    else:
        parsed = yaml.safe_load(text)
    for model in parsed["spec"]["models"]:
        assert validate_instance("Model", model) == []
    for recipe in parsed["spec"]["recipes"]:
        assert validate_instance("DeploymentRecipe", recipe) == []
    for benchmark in parsed["spec"]["performance_references"]:
        assert validate_instance("PerformanceReference", benchmark) == []


def test_write_export_creates_parent(
    seed_catalog: Catalog, tmp_path: Path
) -> None:
    output = tmp_path / "nested" / "catalog.json"
    write_export(seed_catalog, "json", output)
    assert output.is_file()
    assert json.loads(output.read_text(encoding="utf-8"))["kind"] == "CatalogExport"


def test_unsupported_export_format(seed_catalog: Catalog) -> None:
    with pytest.raises(ValueError):
        dump_export(build_export(seed_catalog), "xml")  # type: ignore[arg-type]


def test_template_is_schema_valid_and_honest(seed_catalog: Catalog) -> None:
    template = generate_recipe_template(seed_catalog, "Qwen/Qwen2.5-7B-Instruct@main")
    assert validate_instance("DeploymentRecipe", template.recipe) == []
    assert template.recipe["spec"]["validation"] == {
        "status": "untested",
        "evidence": None,
    }
    assert template.recipe["spec"]["performance_references"] == []
    assert template.recipe["metadata"]["model"] == "Qwen/Qwen2.5-7B-Instruct@main"
    assert "TODO" in template.yaml_text
    parsed = yaml.safe_load(template.yaml_text)
    assert parsed == template.recipe


def test_template_unknown_model(seed_catalog: Catalog) -> None:
    with pytest.raises(RecordNotFoundError):
        generate_recipe_template(seed_catalog, "missing/Model@main")


def test_template_cross_validates_in_a_catalogue(
    tmp_path: Path,
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
) -> None:
    root = write_catalog(models=[make_model()])
    catalog = load_catalog(root)
    template = generate_recipe_template(catalog, "example/Example-1B@main")
    (root / "recipes" / "template.yaml").write_text(template.yaml_text, encoding="utf-8")
    report = validate_catalog(load_catalog(root))
    assert report.valid, [issue.to_dict() for issue in report.errors]


def test_unique_recipe_id_respects_length() -> None:
    base = "a" * 60
    result = unique_recipe_id(base, {base})
    assert result != base
    assert len(result) <= 64
    assert result.endswith("-2")
    assert len(unique_recipe_id("small", {"small", "small-2"})) <= 64