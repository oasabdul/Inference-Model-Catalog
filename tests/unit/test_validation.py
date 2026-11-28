"""Cross-file validation tests: duplicates, references, and condition matching."""

from __future__ import annotations

import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from inference_model_catalog.errors import CatalogNotFoundError
from inference_model_catalog.loader import load_catalog
from inference_model_catalog.validation import validate_catalog, validate_path

BENCHMARK_ID = "bench_" + "a" * 32


def _codes(report: Any, severity: str = "errors") -> list[str]:
    issues = getattr(report, severity)
    return [issue.code for issue in issues]


def test_seed_catalogue_is_valid(seed_catalog_path: Path) -> None:
    report = validate_path(seed_catalog_path)
    assert report.valid
    assert report.counts == {"models": 6, "recipes": 4, "performance_references": 1}
    assert report.errors == []
    assert report.warnings == []


def test_duplicate_model_ids_fail(
    write_catalog: Callable[..., Path], make_model: Callable[..., dict[str, Any]]
) -> None:
    model = make_model()
    root = write_catalog(models=[model, copy.deepcopy(model)])
    report = validate_catalog(load_catalog(root))
    assert not report.valid
    assert "duplicate_id" in _codes(report)


def test_duplicate_benchmark_ids_fail(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
    make_benchmark: Callable[..., dict[str, Any]],
) -> None:
    model = make_model()
    recipe = make_recipe()
    benchmark = make_benchmark()
    root = write_catalog(
        models=[model], recipes=[recipe], benchmarks=[benchmark, copy.deepcopy(benchmark)]
    )
    report = validate_catalog(load_catalog(root))
    assert "duplicate_id" in _codes(report)


def test_recipe_with_unknown_model_fails(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
) -> None:
    root = write_catalog(
        models=[make_model()],
        recipes=[make_recipe(model_id="missing/Model-1B@main")],
    )
    report = validate_catalog(load_catalog(root))
    assert "recipe_model_not_found" in _codes(report)


def test_benchmark_with_unknown_recipe_fails(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
    make_benchmark: Callable[..., dict[str, Any]],
) -> None:
    root = write_catalog(
        models=[make_model()],
        recipes=[make_recipe()],
        benchmarks=[make_benchmark(recipe_id="unknown-recipe")],
    )
    report = validate_catalog(load_catalog(root))
    assert "benchmark_recipe_not_found" in _codes(report)


def test_recipe_with_unknown_performance_reference_fails(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
) -> None:
    root = write_catalog(
        models=[make_model()],
        recipes=[make_recipe(performance_references=[BENCHMARK_ID])],
    )
    report = validate_catalog(load_catalog(root))
    assert "performance_reference_not_found" in _codes(report)


def test_parallelism_exceeding_gpu_count_fails(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
) -> None:
    recipe = make_recipe()
    recipe["spec"]["deployment"]["tensor_parallel_size"] = 4
    root = write_catalog(models=[make_model()], recipes=[recipe])
    report = validate_catalog(load_catalog(root))
    assert "parallelism_exceeds_gpu_count" in _codes(report)


def test_max_model_len_above_context_is_a_warning(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
) -> None:
    recipe = make_recipe()
    recipe["spec"]["deployment"]["max_model_len"] = 16384
    root = write_catalog(
        models=[make_model(context_length=8192)],
        recipes=[recipe],
    )
    report = validate_catalog(load_catalog(root))
    assert report.valid
    assert "max_model_len_exceeds_context" in _codes(report, "warnings")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("runtime_version", "9.9.9"),
        ("gpu_model", "NVIDIA H100 SXM"),
        ("gpu_count", 2),
        ("quantization", "fp16"),
        ("context_length", 10000),
        ("model_revision", "release-v9"),
    ],
)
def test_benchmark_condition_mismatches_fail(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
    make_benchmark: Callable[..., dict[str, Any]],
    field: str,
    value: Any,
) -> None:
    recipe = make_recipe(performance_references=[BENCHMARK_ID])
    benchmark = make_benchmark()
    benchmark["spec"]["conditions"][field] = value
    root = write_catalog(
        models=[make_model()], recipes=[recipe], benchmarks=[benchmark]
    )
    report = validate_catalog(load_catalog(root))
    assert not report.valid
    assert "benchmark_condition_mismatch" in _codes(report)


def test_benchmark_context_below_recipe_max_is_allowed(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
    make_benchmark: Callable[..., dict[str, Any]],
) -> None:
    recipe = make_recipe(performance_references=[BENCHMARK_ID])
    benchmark = make_benchmark()
    benchmark["spec"]["conditions"]["context_length"] = 4096
    root = write_catalog(models=[make_model()], recipes=[recipe], benchmarks=[benchmark])
    report = validate_catalog(load_catalog(root))
    assert report.valid
    assert "benchmark_condition_mismatch" not in _codes(report)


def test_gpu_model_condition_is_case_insensitive(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
    make_benchmark: Callable[..., dict[str, Any]],
) -> None:
    recipe = make_recipe(performance_references=[BENCHMARK_ID])
    benchmark = make_benchmark()
    benchmark["spec"]["conditions"]["gpu_model"] = "nvidia l40s"
    root = write_catalog(models=[make_model()], recipes=[recipe], benchmarks=[benchmark])
    report = validate_catalog(load_catalog(root))
    assert report.valid


def test_plaintext_secret_in_env_fails(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
) -> None:
    recipe = make_recipe()
    recipe["spec"]["container"]["env"] = {"HF_TOKEN": "hf_literal_secret"}
    root = write_catalog(models=[make_model()], recipes=[recipe])
    report = validate_catalog(load_catalog(root))
    assert "plaintext_secret_in_recipe" in _codes(report)


def test_env_placeholder_for_secret_is_allowed(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
) -> None:
    recipe = make_recipe()
    recipe["spec"]["container"]["env"] = {"HF_TOKEN": "${HF_TOKEN}"}
    root = write_catalog(models=[make_model()], recipes=[recipe])
    report = validate_catalog(load_catalog(root))
    assert report.valid


def test_benchmark_not_listed_by_recipe_warns(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
    make_benchmark: Callable[..., dict[str, Any]],
) -> None:
    root = write_catalog(
        models=[make_model()], recipes=[make_recipe()], benchmarks=[make_benchmark()]
    )
    report = validate_catalog(load_catalog(root))
    assert report.valid
    assert "benchmark_not_listed_by_recipe" in _codes(report, "warnings")


def test_measured_benchmark_on_unconfirmed_recipe_warns(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
    make_benchmark: Callable[..., dict[str, Any]],
) -> None:
    recipe = make_recipe(performance_references=[BENCHMARK_ID])
    benchmark = make_benchmark(
        measurement_type="measured",
        source="https://example.com/run",
        metrics={
            "output_tokens_per_second": 12.5,
            "ttft_p50_seconds": None,
            "ttft_p95_seconds": None,
            "e2e_latency_p95_seconds": None,
            "requests_per_second": None,
        },
    )
    root = write_catalog(models=[make_model()], recipes=[recipe], benchmarks=[benchmark])
    report = validate_catalog(load_catalog(root))
    assert "measured_benchmark_on_unconfirmed_recipe" in _codes(report, "warnings")


def test_validate_file_inside_catalog_uses_cross_file_checks(
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
) -> None:
    root = write_catalog(models=[make_model()], recipes=[make_recipe()])
    recipe_path = next((root / "recipes").glob("*.yaml"))
    report = validate_path(recipe_path)
    assert report.valid
    assert report.scope == "file"


def test_standalone_file_checks_schema_only(
    tmp_path: Path, make_recipe: Callable[..., dict[str, Any]]
) -> None:
    import yaml

    path = tmp_path / "standalone.yaml"
    path.write_text(yaml.safe_dump(make_recipe(), sort_keys=False), encoding="utf-8")
    report = validate_path(path)
    assert report.valid
    assert report.scope == "standalone"
    assert "cross_file_checks_skipped" in _codes(report, "warnings")


def test_missing_models_directory_fails(tmp_path: Path) -> None:
    report = validate_path(tmp_path)
    assert not report.valid
    assert "missing_models_directory" in _codes(report)


def test_validate_missing_path_raises(tmp_path: Path) -> None:
    with pytest.raises(CatalogNotFoundError):
        validate_path(tmp_path / "does-not-exist")