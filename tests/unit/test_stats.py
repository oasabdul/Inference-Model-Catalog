"""Catalogue statistics tests for the module and the CLI command."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from inference_model_catalog.cli import app
from inference_model_catalog.stats import build_statistics

BENCHMARK_ID = "bench_" + "a" * 32


def _json(output: str) -> dict[str, Any]:
    return json.loads(output)


def test_build_statistics_for_seed(seed_catalog: Any) -> None:
    statistics = build_statistics(seed_catalog)
    assert statistics.counts == {
        "models": 6,
        "recipes": 4,
        "performance_references": 1,
    }
    assert statistics.validation_status == {
        "confirmed_tested": 0,
        "expected_compatible": 2,
        "known_incompatible": 0,
        "untested": 2,
    }
    assert statistics.runtime_engine == {"sglang": 1, "vllm": 3}
    assert statistics.gpu_model == {
        "NVIDIA A100-SXM4-80GB": 1,
        "NVIDIA GeForce RTX 4090": 1,
        "NVIDIA L40S": 1,
        "NVIDIA RTX PRO 6000 Blackwell": 1,
    }
    assert statistics.quantization == {"bf16": 4}
    assert statistics.performance_reference_measurement_type == {
        "measured": 0,
        "estimated": 1,
    }
    assert statistics.recipes_with_measured_performance == 0
    assert statistics.recipes_without_measured_performance == 4


def test_stats_json_is_deterministic(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(
        app, ["--catalog", str(seed_catalog_path), "stats", "--json"]
    )
    assert result.exit_code == 0
    payload = _json(result.output)
    assert payload["catalog"] == str(seed_catalog_path.resolve())
    assert payload["counts"] == {
        "models": 6,
        "recipes": 4,
        "performance_references": 1,
    }
    assert payload["validation_status"] == {
        "confirmed_tested": 0,
        "expected_compatible": 2,
        "known_incompatible": 0,
        "untested": 2,
    }
    assert payload["runtime_engine"] == {"sglang": 1, "vllm": 3}
    assert payload["quantization"] == {"bf16": 4}
    assert payload["performance_references"] == {"measured": 0, "estimated": 1}
    assert payload["recipes"] == {
        "with_measured_performance": 0,
        "without_measured_performance": 4,
    }
    for section in ("runtime_engine", "gpu_model", "quantization"):
        assert list(payload[section]) == sorted(payload[section])
    assert list(payload["validation_status"]) == sorted(payload["validation_status"])


def test_stats_text(runner: Any, seed_catalog_path: Path) -> None:
    result = runner.invoke(app, ["--catalog", str(seed_catalog_path), "stats"])
    assert result.exit_code == 0
    assert "Models: 6  Recipes: 4  Performance references: 1" in result.output
    assert "Validation status:" in result.output
    assert "expected_compatible: 2" in result.output
    assert "vllm: 3" in result.output
    assert "bf16: 4" in result.output
    assert "measured: 0" in result.output
    assert "estimated: 1" in result.output
    assert "Recipes with measured performance: 0" in result.output
    assert "Recipes without measured performance: 4" in result.output


def test_stats_reports_measured_performance(
    runner: Any,
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
    make_benchmark: Callable[..., dict[str, Any]],
) -> None:
    root = write_catalog(
        models=[make_model()],
        recipes=[
            make_recipe(
                validation={
                    "status": "confirmed_tested",
                    "evidence": "Verified on NVIDIA L40S during CI run 42.",
                },
                performance_references=[BENCHMARK_ID],
            )
        ],
        benchmarks=[
            make_benchmark(
                measurement_type="measured",
                source="https://example.com/benchmarks/42",
                metrics={
                    "output_tokens_per_second": 128.5,
                    "ttft_p50_seconds": None,
                    "ttft_p95_seconds": None,
                    "e2e_latency_p95_seconds": None,
                    "requests_per_second": None,
                },
            )
        ],
    )
    result = runner.invoke(app, ["--catalog", str(root), "stats", "--json"])
    assert result.exit_code == 0
    payload = _json(result.output)
    assert payload["validation_status"]["confirmed_tested"] == 1
    assert payload["performance_references"] == {"measured": 1, "estimated": 0}
    assert payload["recipes"] == {
        "with_measured_performance": 1,
        "without_measured_performance": 0,
    }


def test_stats_invalid_catalogue_exits_nonzero(
    runner: Any,
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
) -> None:
    root = write_catalog(
        models=[make_model()],
        recipes=[make_recipe(model_id="missing/Model@main")],
    )
    result = runner.invoke(app, ["--catalog", str(root), "stats"])
    assert result.exit_code == 1
    assert "catalogue validation failed" in result.output
    assert "recipe_model_not_found" in result.output
