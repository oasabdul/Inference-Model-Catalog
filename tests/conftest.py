"""Shared fixtures and small catalogue factories for tests."""

from __future__ import annotations

import copy
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

from inference_model_catalog.loader import Catalog, load_catalog
from inference_model_catalog.validation import validate_catalog

REPO_ROOT = Path(__file__).resolve().parents[1]
SEED_CATALOG = REPO_ROOT / "catalog"
BENCHMARK_ID = "bench_" + "a" * 32


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def seed_catalog_path() -> Path:
    return SEED_CATALOG


@pytest.fixture(scope="session")
def seed_catalog() -> Catalog:
    catalog = load_catalog(SEED_CATALOG)
    report = validate_catalog(catalog)
    assert report.valid, [issue.to_dict() for issue in report.errors]
    return catalog


@pytest.fixture
def make_model() -> Callable[..., dict[str, Any]]:
    def _make(
        model_id: str = "example/Example-1B@main",
        *,
        name: str = "Example 1B",
        publisher: str = "example",
        **spec_overrides: Any,
    ) -> dict[str, Any]:
        spec: dict[str, Any] = {
            "source": "https://huggingface.co/example/Example-1B",
            "revision": "main",
            "architecture": "transformer",
            "parameter_count": 1_000_000_000,
            "expert_count": None,
            "context_length": 8192,
            "license": "apache-2.0",
            "supported_quantizations": ["bf16", "fp16"],
            "required_runtime_features": ["tensor-parallel", "openai-api"],
            "notes": [],
        }
        spec.update(spec_overrides)
        return {
            "apiVersion": "pai/v1",
            "kind": "Model",
            "metadata": {"id": model_id, "name": name, "publisher": publisher},
            "spec": spec,
        }

    return _make


@pytest.fixture
def make_recipe() -> Callable[..., dict[str, Any]]:
    def _make(
        recipe_id: str = "example-1b-vllm-l40s",
        *,
        model_id: str = "example/Example-1B@main",
        name: str = "Example 1B on vLLM L40S",
        runtime: dict[str, Any] | None = None,
        hardware: dict[str, Any] | None = None,
        deployment: dict[str, Any] | None = None,
        validation: dict[str, Any] | None = None,
        performance_references: list[str] | None = None,
        **spec_overrides: Any,
    ) -> dict[str, Any]:
        spec: dict[str, Any] = {
            "runtime": runtime or {"engine": "vllm", "version": "0.10.1"},
            "hardware": hardware
            or {
                "vendor": "nvidia",
                "gpu_model": "NVIDIA L40S",
                "gpu_count": 1,
                "gpu_memory_gb": 48,
            },
            "deployment": deployment
            or {
                "quantization": "bf16",
                "tensor_parallel_size": 1,
                "pipeline_parallel_size": 1,
                "max_model_len": 8192,
                "gpu_memory_utilization": 0.9,
                "max_num_seqs": 32,
            },
            "container": {"image": "example/image:1", "env": {}},
            "command": [],
            "validation": validation or {"status": "untested", "evidence": None},
            "limitations": [],
            "performance_references": performance_references or [],
        }
        spec.update(spec_overrides)
        return {
            "apiVersion": "pai/v1",
            "kind": "DeploymentRecipe",
            "metadata": {"id": recipe_id, "name": name, "model": model_id},
            "spec": spec,
        }

    return _make


@pytest.fixture
def make_benchmark() -> Callable[..., dict[str, Any]]:
    def _make(
        recipe_id: str = "example-1b-vllm-l40s",
        *,
        benchmark_id: str = BENCHMARK_ID,
        measurement_type: str = "estimated",
        conditions: dict[str, Any] | None = None,
        metrics: dict[str, Any] | None = None,
        source: str | None = None,
        assumptions: list[str] | None = None,
        notes: str = "Test fixture; no performance values asserted.",
    ) -> dict[str, Any]:
        spec: dict[str, Any] = {
            "recipe_id": recipe_id,
            "measurement_type": measurement_type,
            "conditions": conditions
            or {
                "model_revision": "main",
                "runtime_version": "0.10.1",
                "gpu_model": "NVIDIA L40S",
                "gpu_count": 1,
                "quantization": "bf16",
                "context_length": 8192,
                "concurrency": 8,
                "input_tokens": 256,
                "output_tokens": 128,
                "workload_profile": "concurrent-chat",
            },
            "metrics": metrics
            or {
                "output_tokens_per_second": None,
                "ttft_p50_seconds": None,
                "ttft_p95_seconds": None,
                "e2e_latency_p95_seconds": None,
                "requests_per_second": None,
            },
            "source": source,
            "notes": notes,
        }
        if assumptions is not None:
            spec["assumptions"] = assumptions
        elif measurement_type == "estimated":
            spec["assumptions"] = ["No performance values asserted."]
        return {
            "apiVersion": "pai/v1",
            "kind": "PerformanceReference",
            "metadata": {"id": benchmark_id, "name": "Test benchmark"},
            "spec": spec,
        }

    return _make


@pytest.fixture
def write_catalog(tmp_path: Path) -> Callable[..., Path]:
    def _slug(value: Any) -> str:
        text = str(value)
        return re.sub(r"[^A-Za-z0-9._-]+", "_", text)[:100]

    def _write(
        *,
        models: list[dict[str, Any]] | None = None,
        recipes: list[dict[str, Any]] | None = None,
        benchmarks: list[dict[str, Any]] | None = None,
        root: Path | None = None,
    ) -> Path:
        target = root or tmp_path
        for directory in ("models", "recipes", "benchmarks"):
            (target / directory).mkdir(parents=True, exist_ok=True)
        groups = [
            ("models", copy.deepcopy(models or [])),
            ("recipes", copy.deepcopy(recipes or [])),
            ("benchmarks", copy.deepcopy(benchmarks or [])),
        ]
        for directory, records in groups:
            for index, record in enumerate(records):
                record_id = record.get("metadata", {}).get("id", f"record-{index}")
                filename = f"{index:02d}-{_slug(record_id)}.yaml"
                path = target / directory / filename
                path.write_text(
                    yaml.safe_dump(record, sort_keys=False, allow_unicode=True),
                    encoding="utf-8",
                )
        return target

    return _write


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()