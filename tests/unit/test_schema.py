"""Positive and negative JSON Schema cases for all three record kinds."""

from __future__ import annotations

import copy
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from inference_model_catalog.schema import (
    get_validator,
    iter_schema_errors,
    load_schema,
    validate_instance,
)

MODEL_KIND = "Model"
RECIPE_KIND = "DeploymentRecipe"
BENCHMARK_KIND = "PerformanceReference"


def _codes(kind: str, record: dict[str, Any]) -> list[str]:
    return [violation.code for violation in iter_schema_errors(kind, record)]


def _paths(kind: str, record: dict[str, Any]) -> list[str]:
    return [violation.path for violation in iter_schema_errors(kind, record)]


@pytest.mark.parametrize("kind", [MODEL_KIND, RECIPE_KIND, BENCHMARK_KIND])
def test_schemas_are_valid_draft_2020_12(kind: str) -> None:
    schema = load_schema(kind)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    Draft202012Validator.check_schema(schema)
    assert get_validator(kind).schema is schema


def test_valid_model_passes(make_model: Any) -> None:
    assert validate_instance(MODEL_KIND, make_model()) == []


def test_model_missing_field_fails(make_model: Any) -> None:
    record = make_model()
    del record["spec"]["license"]
    assert "schema_missing_field" in _codes(MODEL_KIND, record)


def test_model_unknown_key_fails(make_model: Any) -> None:
    record = make_model()
    record["spec"]["invented_field"] = 1
    record["unexpected"] = True
    codes = _codes(MODEL_KIND, record)
    assert codes.count("schema_unknown_field") == 2


def test_model_invalid_id_fails(make_model: Any) -> None:
    assert "schema_invalid_pattern" in _codes(MODEL_KIND, make_model("no-revision"))


def test_model_negative_parameter_count_fails(make_model: Any) -> None:
    record = make_model(parameter_count=-1)
    assert "schema_below_minimum" in _codes(MODEL_KIND, record)


def test_model_invalid_architecture_fails(make_model: Any) -> None:
    record = make_model(architecture="diffusion")
    assert "schema_invalid_enum" in _codes(MODEL_KIND, record)


def test_mixture_of_experts_requires_expert_count(make_model: Any) -> None:
    record = make_model(architecture="mixture-of-experts", expert_count=None)
    assert "schema_invalid_type" in _codes(MODEL_KIND, record)


def test_model_invalid_source_url_fails(make_model: Any) -> None:
    record = make_model(source="not a URL")
    codes = _codes(MODEL_KIND, record)
    assert "schema_invalid_pattern" in codes or "schema_invalid_format" in codes


def test_valid_recipe_passes(make_recipe: Any) -> None:
    assert validate_instance(RECIPE_KIND, make_recipe()) == []


def test_recipe_missing_validation_fails(make_recipe: Any) -> None:
    record = make_recipe()
    del record["spec"]["validation"]
    assert "schema_missing_field" in _codes(RECIPE_KIND, record)


def test_recipe_invalid_status_fails(make_recipe: Any) -> None:
    record = make_recipe(validation={"status": "probably_fine", "evidence": None})
    assert "schema_invalid_enum" in _codes(RECIPE_KIND, record)


def test_confirmed_tested_requires_evidence(make_recipe: Any) -> None:
    record = make_recipe(validation={"status": "confirmed_tested", "evidence": None})
    assert "schema_invalid_type" in _codes(RECIPE_KIND, record)


def test_confirmed_tested_with_evidence_passes(make_recipe: Any) -> None:
    record = make_recipe(
        validation={
            "status": "confirmed_tested",
            "evidence": "run log at evidence/example-run.txt",
        }
    )
    assert validate_instance(RECIPE_KIND, record) == []


def test_known_incompatible_without_evidence_passes(make_recipe: Any) -> None:
    record = make_recipe(validation={"status": "known_incompatible", "evidence": None})
    assert validate_instance(RECIPE_KIND, record) == []


def test_recipe_invalid_quantization_fails(make_recipe: Any) -> None:
    record = make_recipe()
    record["spec"]["deployment"]["quantization"] = "int3"
    assert "schema_invalid_enum" in _codes(RECIPE_KIND, record)


def test_recipe_invalid_runtime_version_pattern_fails(make_recipe: Any) -> None:
    record = make_recipe(runtime={"engine": "vllm", "version": "bad version!"})
    assert "schema_invalid_pattern" in _codes(RECIPE_KIND, record)


def test_recipe_negative_gpu_count_fails(make_recipe: Any) -> None:
    record = make_recipe(
        hardware={
            "vendor": "nvidia",
            "gpu_model": "NVIDIA L40S",
            "gpu_count": 0,
            "gpu_memory_gb": 48,
        }
    )
    assert "schema_below_minimum" in _codes(RECIPE_KIND, record)


def test_recipe_non_string_command_fails(make_recipe: Any) -> None:
    record = make_recipe(command=["--tensor-parallel-size", 2])
    assert "schema_invalid_type" in _codes(RECIPE_KIND, record)


def test_recipe_command_error_path_includes_array_index(make_recipe: Any) -> None:
    record = make_recipe(command=["--tensor-parallel-size", 2])
    violations = [
        violation
        for violation in iter_schema_errors(RECIPE_KIND, record)
        if violation.validator == "type"
    ]
    assert [violation.path for violation in violations] == ["$.spec.command[1]"]


def test_recipe_bad_env_key_fails(make_recipe: Any) -> None:
    record = make_recipe()
    record["spec"]["container"]["env"] = {"lower-case": "value"}
    assert "schema_invalid_pattern" in _codes(RECIPE_KIND, record)


def test_recipe_unknown_key_fails(make_recipe: Any) -> None:
    record = make_recipe()
    record["spec"]["invented"] = {}
    assert "schema_unknown_field" in _codes(RECIPE_KIND, record)


def test_valid_estimated_benchmark_passes(make_benchmark: Any) -> None:
    assert validate_instance(BENCHMARK_KIND, make_benchmark()) == []


def test_estimated_benchmark_requires_assumptions(make_benchmark: Any) -> None:
    record = make_benchmark()
    del record["spec"]["assumptions"]
    assert "schema_missing_field" in _codes(BENCHMARK_KIND, record)


def test_estimated_benchmark_requires_nonempty_assumptions(make_benchmark: Any) -> None:
    record = make_benchmark(assumptions=[])
    assert "schema_too_few_items" in _codes(BENCHMARK_KIND, record)


def test_measured_benchmark_requires_source(make_benchmark: Any) -> None:
    record = make_benchmark(
        measurement_type="measured",
        source=None,
        metrics={
            "output_tokens_per_second": 100.0,
            "ttft_p50_seconds": None,
            "ttft_p95_seconds": None,
            "e2e_latency_p95_seconds": None,
            "requests_per_second": None,
        },
    )
    assert "$.spec.source" in _paths(BENCHMARK_KIND, record)


def test_measured_benchmark_requires_a_numeric_metric(make_benchmark: Any) -> None:
    record = make_benchmark(
        measurement_type="measured",
        source="https://example.com/benchmark-run",
    )
    assert "schema_no_valid_option" in _codes(BENCHMARK_KIND, record)


def test_measured_benchmark_with_source_and_metric_passes(make_benchmark: Any) -> None:
    record = make_benchmark(
        measurement_type="measured",
        source="https://example.com/benchmark-run",
        metrics={
            "output_tokens_per_second": 42.5,
            "ttft_p50_seconds": None,
            "ttft_p95_seconds": None,
            "e2e_latency_p95_seconds": None,
            "requests_per_second": None,
        },
    )
    assert "$.spec.source" not in _paths(BENCHMARK_KIND, record)


def test_benchmark_unknown_metric_fails(make_benchmark: Any) -> None:
    record = make_benchmark()
    record["spec"]["metrics"]["invented_metric"] = 1.0
    assert "$.spec.metrics" in _paths(BENCHMARK_KIND, record)


def test_benchmark_missing_condition_fails(make_benchmark: Any) -> None:
    record = make_benchmark()
    del record["spec"]["conditions"]["gpu_count"]
    assert "schema_missing_field" in _codes(BENCHMARK_KIND, record)


def test_benchmark_bad_measurement_type_fails(make_benchmark: Any) -> None:
    record = make_benchmark(measurement_type="vibes")
    assert "schema_invalid_enum" in _codes(BENCHMARK_KIND, record)


def test_benchmark_negative_metric_fails(make_benchmark: Any) -> None:
    record = make_benchmark()
    record["spec"]["metrics"]["ttft_p95_seconds"] = -0.1
    assert "schema_below_minimum" in _codes(BENCHMARK_KIND, record)


def test_benchmark_duplicate_assumptions_fails(make_benchmark: Any) -> None:
    record = copy.deepcopy(make_benchmark())
    record["spec"]["assumptions"] = ["same", "same"]
    assert "schema_duplicate_items" in _codes(BENCHMARK_KIND, record)