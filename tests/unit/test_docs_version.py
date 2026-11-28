"""Repository-level quality, documentation, and honesty checks."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

import yaml

from inference_model_catalog import __version__
from inference_model_catalog.constants import VALIDATION_STATUS_VALUES
from inference_model_catalog.loader import load_catalog
from inference_model_catalog.schema import validate_instance
from inference_model_catalog.validation import validate_catalog

REQUIRED_FILES = [
    "README.md",
    "LICENSE",
    "CONTRIBUTING.md",
    "CHANGELOG.md",
    "SECURITY.md",
    "Makefile",
    "MANIFEST.in",
    ".env.example",
    ".gitignore",
    "VERSION",
    "pyproject.toml",
    ".github/workflows/ci.yml",
    "docs/installation.md",
    "docs/configuration.md",
    "docs/architecture.md",
    "docs/usage.md",
    "docs/data-model.md",
    "docs/schema-reference.md",
    "docs/search-api.md",
    "docs/contributing-recipes.md",
    "docs/validation-status.md",
    "docs/troubleshooting.md",
    "docs/development.md",
    "docs/testing.md",
    "docs/security.md",
    "examples/README.md",
]


def test_version_is_consistent(repo_root: Path) -> None:
    version_file = (repo_root / "VERSION").read_text(encoding="utf-8").strip()
    pyproject = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))
    assert version_file == "0.1.0"
    assert pyproject["project"]["version"] == version_file
    assert __version__ == version_file


def test_packaged_and_published_schemas_match(repo_root: Path) -> None:
    published = repo_root / "catalog" / "schemas"
    packaged = repo_root / "src" / "inference_model_catalog" / "schemas"
    names = {"model.schema.json", "recipe.schema.json", "benchmark.schema.json"}
    assert {path.name for path in published.glob("*.json")} == names
    assert {path.name for path in packaged.glob("*.json")} == names
    for name in names:
        published_data = json.loads((published / name).read_text(encoding="utf-8"))
        packaged_data = json.loads((packaged / name).read_text(encoding="utf-8"))
        assert published_data == packaged_data


def test_required_files_exist(repo_root: Path) -> None:
    missing = [name for name in REQUIRED_FILES if not (repo_root / name).is_file()]
    assert missing == []


def test_readme_has_required_sections(repo_root: Path) -> None:
    readme = (repo_root / "README.md").read_text(encoding="utf-8").lower()
    for section in (
        "## overview",
        "## features",
        "## architecture",
        "## quick start",
        "## installation",
        "## configuration",
        "## usage",
        "## integration",
        "## testing",
        "## troubleshooting",
        "## security",
        "## contributing",
        "## licence",
    ):
        assert section in readme


def test_license_is_apache_2(repo_root: Path) -> None:
    license_text = (repo_root / "LICENSE").read_text(encoding="utf-8")
    assert "Apache License" in license_text
    assert "Version 2.0" in license_text


def test_seed_catalogue_counts_and_honesty(repo_root: Path) -> None:
    catalog = load_catalog(repo_root / "catalog")
    report = validate_catalog(catalog)
    assert report.valid
    assert report.warnings == []
    assert 4 <= len(catalog.models) <= 6
    assert 2 <= len(catalog.recipes) <= 4

    for model in catalog.models:
        spec = model.data["spec"]
        assert spec["source"].startswith("https://huggingface.co/")
        assert spec["parameter_count"] > 0
        assert spec["context_length"] > 0

    statuses = []
    for recipe in catalog.recipes:
        status = recipe.data["spec"]["validation"]["status"]
        statuses.append(status)
        assert status in VALIDATION_STATUS_VALUES
        assert status != "confirmed_tested"
        assert status in {"expected_compatible", "untested"}
    assert "untested" in statuses

    for benchmark in catalog.benchmarks:
        spec = benchmark.data["spec"]
        assert spec["measurement_type"] != "measured"
        assert spec["measurement_type"] == "estimated"
        assert spec["assumptions"]
        assert all(value is None for value in spec["metrics"].values())


def test_examples_are_schema_valid(repo_root: Path) -> None:
    recipe = yaml.safe_load(
        (repo_root / "examples" / "recipe-template.yaml").read_text(encoding="utf-8")
    )
    assert validate_instance("DeploymentRecipe", recipe) == []
    assert recipe["spec"]["validation"]["status"] == "untested"
    assert recipe["spec"]["performance_references"] == []

    benchmark = yaml.safe_load(
        (repo_root / "examples" / "estimated-benchmark.yaml").read_text(encoding="utf-8")
    )
    assert validate_instance("PerformanceReference", benchmark) == []
    assert benchmark["spec"]["measurement_type"] == "estimated"
    assert all(value is None for value in benchmark["spec"]["metrics"].values())


def test_env_example_has_no_obvious_secrets(repo_root: Path) -> None:
    text = (repo_root / ".env.example").read_text(encoding="utf-8")
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        assert not value.startswith(("sk-", "hf_", "ghp_", "xoxb-")), key
        assert "password" not in value.lower()
        assert "secret" not in value.lower()


def test_ci_matrix_and_steps(repo_root: Path) -> None:
    text = (repo_root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for version in ("3.11", "3.12", "3.13"):
        assert version in text
    for step in (
        "uv run ruff check .",
        "uv run mypy src",
        'uv run pytest -m "not integration and not gpu" -q',
        "uv run model-catalog validate",
        "uv build",
    ):
        assert step in text


def test_makefile_targets(repo_root: Path) -> None:
    text = (repo_root / "Makefile").read_text(encoding="utf-8")
    for target in ("install:", "lint:", "typecheck:", "test:", "validate:", "demo:", "build:"):
        assert target in text


def test_changelog_mentions_release(repo_root: Path) -> None:
    text = (repo_root / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [0.1.0]" in text
    assert "Keep a Changelog" in text


def test_no_seed_measured_values(seed_catalog: Any) -> None:
    for benchmark in seed_catalog.benchmarks:
        metrics = benchmark.data["spec"]["metrics"]
        assert all(value is None for value in metrics.values())
    assert all(
        recipe.data["spec"]["validation"]["status"] != "confirmed_tested"
        for recipe in seed_catalog.recipes
    )