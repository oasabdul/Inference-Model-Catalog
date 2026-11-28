"""In-memory catalogue search and result shaping."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .constants import PERFORMANCE_METRIC_KEYS
from .loader import Catalog, CatalogRecord


def _dig(data: Any, *keys: str) -> Any:
    current = data
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _string(value: Any, default: str = "") -> str:
    return value if isinstance(value, str) else default


def _integer(value: Any, default: int = 0) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def _number(value: Any, default: float = 0.0) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return default


def metrics_have_values(metrics: Any) -> bool:
    """Return true when at least one metric is a real number (not null)."""

    if not isinstance(metrics, dict):
        return False
    for key in PERFORMANCE_METRIC_KEYS:
        value = metrics.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return True
    return False


@dataclass(frozen=True)
class SearchFilters:
    """Filters accepted by both the in-memory search and SQLite index search."""

    model: str | None = None
    gpu: str | None = None
    gpu_count: int | None = None
    runtime: str | None = None
    quantization: str | None = None
    context: int | None = None
    status: str | None = None

    def normalized(self) -> SearchFilters:
        def clean(value: str | None) -> str | None:
            if value is None:
                return None
            stripped = value.strip()
            return stripped or None

        return SearchFilters(
            model=clean(self.model),
            gpu=clean(self.gpu),
            gpu_count=self.gpu_count,
            runtime=clean(self.runtime),
            quantization=clean(self.quantization),
            context=self.context,
            status=clean(self.status),
        )

    def as_dict(self) -> dict[str, str | int | None]:
        return {
            "model": self.model,
            "gpu": self.gpu,
            "gpu_count": self.gpu_count,
            "runtime": self.runtime,
            "quantization": self.quantization,
            "context": self.context,
            "status": self.status,
        }


@dataclass(frozen=True)
class RecipeResult:
    """One recipe search result shared by the CLI, API, and index."""

    recipe_id: str
    recipe_name: str
    model_id: str
    model_name: str
    publisher: str
    runtime_engine: str
    runtime_version: str
    gpu_vendor: str
    gpu_model: str
    gpu_count: int
    gpu_memory_gb: float
    quantization: str
    tensor_parallel_size: int
    pipeline_parallel_size: int
    max_model_len: int
    validation_status: str
    measured_performance: bool
    estimated_performance: bool
    performance_reference_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "recipe_id": self.recipe_id,
            "recipe_name": self.recipe_name,
            "model_id": self.model_id,
            "model_name": self.model_name,
            "publisher": self.publisher,
            "runtime": {
                "engine": self.runtime_engine,
                "version": self.runtime_version,
            },
            "hardware": {
                "vendor": self.gpu_vendor,
                "gpu_model": self.gpu_model,
                "gpu_count": self.gpu_count,
                "gpu_memory_gb": self.gpu_memory_gb,
            },
            "deployment": {
                "quantization": self.quantization,
                "tensor_parallel_size": self.tensor_parallel_size,
                "pipeline_parallel_size": self.pipeline_parallel_size,
                "max_model_len": self.max_model_len,
            },
            "validation": {
                "status": self.validation_status,
            },
            "measured_performance": self.measured_performance,
            "estimated_performance": self.estimated_performance,
            "performance_reference_count": self.performance_reference_count,
        }

    def matches(self, filters: SearchFilters) -> bool:
        filters = filters.normalized()
        if filters.model:
            needle = filters.model.casefold()
            haystack = f"{self.model_id} {self.model_name} {self.publisher}".casefold()
            if needle not in haystack:
                return False
        if filters.gpu:
            if filters.gpu.casefold() not in self.gpu_model.casefold():
                return False
        if filters.gpu_count is not None and self.gpu_count != filters.gpu_count:
            return False
        if filters.runtime and filters.runtime.casefold() != self.runtime_engine.casefold():
            return False
        if filters.quantization:
            if filters.quantization.casefold() != self.quantization.casefold():
                return False
        if filters.context is not None and self.max_model_len < filters.context:
            return False
        if filters.status and filters.status.casefold() != self.validation_status.casefold():
            return False
        return True


def result_for_recipe(catalog: Catalog, record: CatalogRecord) -> RecipeResult:
    """Build a search result from a schema-valid recipe record."""

    model_id = _string(_dig(record.data, "metadata", "model"))
    model = catalog.find_model(model_id)
    if model is None:
        raise ValueError(f"recipe {record.record_id!r} references unknown model {model_id!r}")

    benchmarks = catalog.benchmarks_for_recipe(record.record_id or "")
    measured = False
    estimated = False
    for benchmark in benchmarks:
        spec = benchmark.data.get("spec")
        if not isinstance(spec, dict):
            continue
        measurement_type = spec.get("measurement_type")
        if measurement_type == "measured" and metrics_have_values(spec.get("metrics")):
            measured = True
        elif measurement_type == "estimated" and metrics_have_values(spec.get("metrics")):
            estimated = True

    return RecipeResult(
        recipe_id=_string(record.record_id),
        recipe_name=_string(record.name),
        model_id=model_id,
        model_name=_string(model.name),
        publisher=_string(_dig(model.data, "metadata", "publisher")),
        runtime_engine=_string(_dig(record.data, "spec", "runtime", "engine")),
        runtime_version=_string(_dig(record.data, "spec", "runtime", "version")),
        gpu_vendor=_string(_dig(record.data, "spec", "hardware", "vendor")),
        gpu_model=_string(_dig(record.data, "spec", "hardware", "gpu_model")),
        gpu_count=_integer(_dig(record.data, "spec", "hardware", "gpu_count")),
        gpu_memory_gb=_number(_dig(record.data, "spec", "hardware", "gpu_memory_gb")),
        quantization=_string(_dig(record.data, "spec", "deployment", "quantization")),
        tensor_parallel_size=_integer(
            _dig(record.data, "spec", "deployment", "tensor_parallel_size")
        ),
        pipeline_parallel_size=_integer(
            _dig(record.data, "spec", "deployment", "pipeline_parallel_size")
        ),
        max_model_len=_integer(_dig(record.data, "spec", "deployment", "max_model_len")),
        validation_status=_string(_dig(record.data, "spec", "validation", "status")),
        measured_performance=measured,
        estimated_performance=estimated,
        performance_reference_count=len(benchmarks),
    )


def search_catalog(catalog: Catalog, filters: SearchFilters) -> list[RecipeResult]:
    """Search recipes in memory. Results are sorted by model id and recipe id."""

    normalized = filters.normalized()
    results = [
        result_for_recipe(catalog, record)
        for record in catalog.recipes
        if record.record_id is not None
    ]
    filtered = [result for result in results if result.matches(normalized)]
    return sorted(filtered, key=lambda result: (result.model_id, result.recipe_id))


def model_summary(catalog: Catalog, record: CatalogRecord) -> dict[str, Any]:
    """Return the compact model representation used by list/show/API."""

    return {
        "id": _string(record.record_id),
        "name": _string(record.name),
        "publisher": _string(_dig(record.data, "metadata", "publisher")),
        "architecture": _string(_dig(record.data, "spec", "architecture")),
        "parameter_count": _integer(_dig(record.data, "spec", "parameter_count")),
        "expert_count": _dig(record.data, "spec", "expert_count"),
        "context_length": _integer(_dig(record.data, "spec", "context_length")),
        "license": _string(_dig(record.data, "spec", "license")),
        "revision": _string(_dig(record.data, "spec", "revision")),
        "recipe_count": len(catalog.recipes_for_model(record.record_id or "")),
    }