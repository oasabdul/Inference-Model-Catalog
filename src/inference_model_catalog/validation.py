"""Schema and cross-file validation for catalogue records."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .constants import (
    BENCHMARK_KIND,
    DIRECTORY_TO_KIND,
    ENV_PLACEHOLDER_RE,
    MODEL_KIND,
    RECIPE_KIND,
    SENSITIVE_ENV_KEY_RE,
    VALIDATION_STATUS_VALUES,
)
from .errors import CatalogNotFoundError
from .loader import Catalog, CatalogRecord, load_catalog, load_record_file
from .report import Issue, ValidationReport
from .schema import iter_schema_errors

_SENSITIVE_ENV_RE = re.compile(SENSITIVE_ENV_KEY_RE)
_ENV_PLACEHOLDER_RE = re.compile(ENV_PLACEHOLDER_RE)


def _dig(data: Any, *keys: str) -> Any:
    current = data
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _normalize_name(value: str) -> str:
    return " ".join(value.split()).casefold()


def _records_by_id(records: list[CatalogRecord]) -> dict[str, CatalogRecord]:
    result: dict[str, CatalogRecord] = {}
    for record in records:
        if record.record_id is not None:
            result[record.record_id] = record
    return result


def _issue(
    severity: str,
    code: str,
    message: str,
    path: str,
    file: str | None,
) -> Issue:
    assert severity in ("error", "warning")
    return Issue(
        severity=severity,  # type: ignore[arg-type]
        code=code,
        message=message,
        path=path,
        file=file,
    )


def _check_duplicates(
    report: ValidationReport,
    catalog: Catalog,
    kind: str,
    records: list[CatalogRecord],
) -> None:
    grouped: dict[str, list[CatalogRecord]] = {}
    for record in records:
        if record.record_id is not None:
            grouped.setdefault(record.record_id, []).append(record)
    for record_id in sorted(grouped):
        group = grouped[record_id]
        if len(group) < 2:
            continue
        first = catalog.relative_path(group[0])
        for duplicate in group[1:]:
            report.errors.append(
                _issue(
                    "error",
                    "duplicate_id",
                    f"duplicate {kind} id {record_id!r}; first seen in {first}",
                    "metadata.id",
                    catalog.relative_path(duplicate),
                )
            )


def _check_recipe(
    report: ValidationReport,
    catalog: Catalog,
    record: CatalogRecord,
    models_by_id: dict[str, CatalogRecord],
    benchmarks_by_id: dict[str, CatalogRecord],
) -> None:
    file = catalog.relative_path(record)
    model_id = _dig(record.data, "metadata", "model")
    model: CatalogRecord | None = None
    if isinstance(model_id, str):
        model = models_by_id.get(model_id)
        if model is None:
            report.errors.append(
                _issue(
                    "error",
                    "recipe_model_not_found",
                    f"recipe references unknown model {model_id!r}",
                    "metadata.model",
                    file,
                )
            )
    if model is not None:
        context_length = _dig(model.data, "spec", "context_length")
        max_model_len = _dig(record.data, "spec", "deployment", "max_model_len")
        if isinstance(context_length, int) and isinstance(max_model_len, int):
            if max_model_len > context_length:
                report.warnings.append(
                    _issue(
                        "warning",
                        "max_model_len_exceeds_context",
                        f"deployment.max_model_len {max_model_len} exceeds the model's"
                        f" native context_length {context_length}; document any RoPE scaling",
                        "spec.deployment.max_model_len",
                        file,
                    )
                )

    gpu_count = _dig(record.data, "spec", "hardware", "gpu_count")
    tensor_parallel = _dig(record.data, "spec", "deployment", "tensor_parallel_size")
    pipeline_parallel = _dig(record.data, "spec", "deployment", "pipeline_parallel_size")
    if all(isinstance(value, int) for value in (gpu_count, tensor_parallel, pipeline_parallel)):
        if tensor_parallel * pipeline_parallel > gpu_count:
            report.errors.append(
                _issue(
                    "error",
                    "parallelism_exceeds_gpu_count",
                    f"tensor_parallel_size * pipeline_parallel_size"
                    f" ({tensor_parallel} * {pipeline_parallel}) exceeds gpu_count"
                    f" ({gpu_count})",
                    "spec.deployment.tensor_parallel_size",
                    file,
                )
            )

    references = _dig(record.data, "spec", "performance_references")
    if isinstance(references, list):
        for index, benchmark_id in enumerate(references):
            if isinstance(benchmark_id, str) and benchmark_id not in benchmarks_by_id:
                report.errors.append(
                    _issue(
                        "error",
                        "performance_reference_not_found",
                        f"recipe references unknown performance reference {benchmark_id!r}",
                        f"spec.performance_references[{index}]",
                        file,
                    )
                )

    env = _dig(record.data, "spec", "container", "env")
    if isinstance(env, dict):
        for key in sorted(env):
            value = env[key]
            if not isinstance(key, str) or not isinstance(value, str):
                continue
            if not _SENSITIVE_ENV_RE.search(key.upper()):
                continue
            if value == "" or _ENV_PLACEHOLDER_RE.fullmatch(value):
                continue
            report.errors.append(
                _issue(
                    "error",
                    "plaintext_secret_in_recipe",
                    f"environment key {key!r} looks like a credential;"
                    " use a ${VAR} placeholder supplied at deploy time",
                    f"spec.container.env.{key}",
                    file,
                )
            )


def _condition_mismatch(
    report: ValidationReport,
    file: str,
    field: str,
    actual: Any,
    expected: Any,
) -> None:
    report.errors.append(
        _issue(
            "error",
            "benchmark_condition_mismatch",
            f"conditions.{field} {actual!r} does not match recipe value {expected!r}",
            f"spec.conditions.{field}",
            file,
        )
    )


def _check_benchmark(
    report: ValidationReport,
    catalog: Catalog,
    record: CatalogRecord,
    recipes_by_id: dict[str, CatalogRecord],
    models_by_id: dict[str, CatalogRecord],
) -> None:
    file = catalog.relative_path(record)
    recipe_id = _dig(record.data, "spec", "recipe_id")
    recipe: CatalogRecord | None = None
    if isinstance(recipe_id, str):
        recipe = recipes_by_id.get(recipe_id)
        if recipe is None:
            report.errors.append(
                _issue(
                    "error",
                    "benchmark_recipe_not_found",
                    f"performance reference references unknown recipe {recipe_id!r}",
                    "spec.recipe_id",
                    file,
                )
            )
    if recipe is None:
        return

    conditions = _dig(record.data, "spec", "conditions")
    if isinstance(conditions, dict):
        runtime_version = _dig(recipe.data, "spec", "runtime", "version")
        if isinstance(conditions.get("runtime_version"), str) and isinstance(
            runtime_version, str
        ):
            if conditions["runtime_version"] != runtime_version:
                _condition_mismatch(
                    report,
                    file,
                    "runtime_version",
                    conditions["runtime_version"],
                    runtime_version,
                )

        gpu_model = _dig(recipe.data, "spec", "hardware", "gpu_model")
        if isinstance(conditions.get("gpu_model"), str) and isinstance(gpu_model, str):
            if _normalize_name(conditions["gpu_model"]) != _normalize_name(gpu_model):
                _condition_mismatch(
                    report, file, "gpu_model", conditions["gpu_model"], gpu_model
                )

        gpu_count = _dig(recipe.data, "spec", "hardware", "gpu_count")
        if isinstance(conditions.get("gpu_count"), int) and isinstance(gpu_count, int):
            if conditions["gpu_count"] != gpu_count:
                _condition_mismatch(
                    report, file, "gpu_count", conditions["gpu_count"], gpu_count
                )

        quantization = _dig(recipe.data, "spec", "deployment", "quantization")
        if isinstance(conditions.get("quantization"), str) and isinstance(
            quantization, str
        ):
            if conditions["quantization"].casefold() != quantization.casefold():
                _condition_mismatch(
                    report,
                    file,
                    "quantization",
                    conditions["quantization"],
                    quantization,
                )

        context_length = conditions.get("context_length")
        max_model_len = _dig(recipe.data, "spec", "deployment", "max_model_len")
        if isinstance(context_length, int) and isinstance(max_model_len, int):
            if context_length > max_model_len:
                _condition_mismatch(
                    report, file, "context_length", context_length, max_model_len
                )

        recipe_model_id = _dig(recipe.data, "metadata", "model")
        model = models_by_id.get(recipe_model_id) if isinstance(recipe_model_id, str) else None
        model_revision = _dig(model.data, "spec", "revision") if model is not None else None
        if isinstance(conditions.get("model_revision"), str) and isinstance(
            model_revision, str
        ):
            if conditions["model_revision"] != model_revision:
                _condition_mismatch(
                    report,
                    file,
                    "model_revision",
                    conditions["model_revision"],
                    model_revision,
                )

    listed_references = _dig(recipe.data, "spec", "performance_references")
    benchmark_id = record.record_id
    if (
        benchmark_id is not None
        and isinstance(listed_references, list)
        and benchmark_id not in listed_references
    ):
        report.warnings.append(
            _issue(
                "warning",
                "benchmark_not_listed_by_recipe",
                f"recipe {recipe_id!r} does not list this performance reference"
                " in spec.performance_references",
                "metadata.id",
                file,
            )
        )

    measurement_type = _dig(record.data, "spec", "measurement_type")
    status = _dig(recipe.data, "spec", "validation", "status")
    if measurement_type == "measured" and status != "confirmed_tested":
        report.warnings.append(
            _issue(
                "warning",
                "measured_benchmark_on_unconfirmed_recipe",
                "a measured performance reference is attached to a recipe that is not"
                " marked confirmed_tested; review the evidence and status together",
                "spec.measurement_type",
                file,
            )
        )


def validate_catalog(catalog: Catalog) -> ValidationReport:
    """Run schema and cross-reference validation over a loaded catalogue."""

    report = ValidationReport(
        catalog=str(catalog.root),
        scope="catalog",
        files_checked=catalog.files_checked,
        counts=catalog.counts,
        compatibility=catalog.compatibility_counts,
    )
    report.errors.extend(catalog.load_errors)

    records = sorted(catalog.all_records, key=lambda record: catalog.relative_path(record))
    for record in records:
        file = catalog.relative_path(record)
        for violation in iter_schema_errors(record.kind, record.data):
            report.errors.append(
                _issue(
                    "error",
                    violation.code,
                    violation.message,
                    violation.path,
                    file,
                )
            )

    _check_duplicates(report, catalog, MODEL_KIND, catalog.models)
    _check_duplicates(report, catalog, RECIPE_KIND, catalog.recipes)
    _check_duplicates(report, catalog, BENCHMARK_KIND, catalog.benchmarks)

    models_by_id = _records_by_id(catalog.models)
    recipes_by_id = _records_by_id(catalog.recipes)
    benchmarks_by_id = _records_by_id(catalog.benchmarks)

    for recipe in sorted(catalog.recipes, key=lambda record: catalog.relative_path(record)):
        _check_recipe(report, catalog, recipe, models_by_id, benchmarks_by_id)
    for benchmark in sorted(
        catalog.benchmarks, key=lambda record: catalog.relative_path(record)
    ):
        _check_benchmark(report, catalog, benchmark, recipes_by_id, models_by_id)

    return report


def _find_containing_catalog(path: Path) -> Path | None:
    for parent in path.parents:
        if parent.name in DIRECTORY_TO_KIND and (parent.parent / "models").is_dir():
            return parent.parent
    return None


def _validate_standalone(path: Path) -> ValidationReport:
    record, issues = load_record_file(path)
    report = ValidationReport(
        catalog=str(path),
        scope="standalone",
        files_checked=1,
        counts={"models": 0, "recipes": 0, "performance_references": 0},
        compatibility={status: 0 for status in VALIDATION_STATUS_VALUES},
    )
    report.errors.extend(issues)
    if record is not None:
        if record.kind == MODEL_KIND:
            report.counts["models"] = 1
        elif record.kind == RECIPE_KIND:
            report.counts["recipes"] = 1
            status = _dig(record.data, "spec", "validation", "status")
            if isinstance(status, str) and status in report.compatibility:
                report.compatibility[status] += 1
        elif record.kind == BENCHMARK_KIND:
            report.counts["performance_references"] = 1
        for violation in iter_schema_errors(record.kind, record.data):
            report.errors.append(
                _issue(
                    "error",
                    violation.code,
                    violation.message,
                    violation.path,
                    str(path),
                )
            )
    report.warnings.append(
        _issue(
            "warning",
            "cross_file_checks_skipped",
            "standalone file validation checks the schema only;"
            " run validation on the catalogue directory to check references",
            "$",
            str(path),
        )
    )
    return report


def validate_path(path: Path) -> ValidationReport:
    """Validate a catalogue directory, a file inside one, or a standalone record."""

    path = path.expanduser().resolve()
    if not path.exists():
        raise CatalogNotFoundError(f"catalogue path does not exist: {path}")
    if path.is_dir():
        return validate_catalog(load_catalog(path))
    if path.is_file():
        root = _find_containing_catalog(path)
        if root is not None:
            report = validate_catalog(load_catalog(root))
            report.scope = "file"
            return report
        return _validate_standalone(path)
    raise CatalogNotFoundError(f"unsupported catalogue path: {path}")