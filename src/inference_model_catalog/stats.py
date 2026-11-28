"""Deterministic catalogue statistics derived from loaded records."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any

from .constants import VALIDATION_STATUS_VALUES
from .loader import Catalog
from .search import result_for_recipe

_MEASUREMENT_TYPES = ("measured", "estimated")


def _sorted_counts(values: Counter[str]) -> dict[str, int]:
    return {value: values[value] for value in sorted(values)}


@dataclass(frozen=True)
class CatalogStatistics:
    """Counts and distributions for one validated catalogue."""

    catalog: str
    counts: dict[str, int]
    validation_status: dict[str, int]
    runtime_engine: dict[str, int]
    gpu_model: dict[str, int]
    quantization: dict[str, int]
    performance_reference_measurement_type: dict[str, int]
    recipes_with_measured_performance: int
    recipes_without_measured_performance: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "catalog": self.catalog,
            "counts": dict(self.counts),
            "validation_status": dict(self.validation_status),
            "runtime_engine": dict(self.runtime_engine),
            "gpu_model": dict(self.gpu_model),
            "quantization": dict(self.quantization),
            "performance_references": dict(
                self.performance_reference_measurement_type
            ),
            "recipes": {
                "with_measured_performance": self.recipes_with_measured_performance,
                "without_measured_performance": self.recipes_without_measured_performance,
            },
        }


def build_statistics(catalog: Catalog) -> CatalogStatistics:
    """Build deterministic statistics from a validated, loaded catalogue."""

    results = [
        result_for_recipe(catalog, record)
        for record in catalog.recipes
        if record.record_id is not None
    ]

    runtime_engine: Counter[str] = Counter()
    gpu_model: Counter[str] = Counter()
    quantization: Counter[str] = Counter()
    measured_recipes = 0
    for result in results:
        runtime_engine[result.runtime_engine] += 1
        gpu_model[result.gpu_model] += 1
        quantization[result.quantization] += 1
        if result.measured_performance:
            measured_recipes += 1

    measurement_type: Counter[str] = Counter()
    for benchmark in catalog.benchmarks:
        spec = benchmark.data.get("spec")
        value = spec.get("measurement_type") if isinstance(spec, dict) else None
        if isinstance(value, str):
            measurement_type[value] += 1

    status_counts = catalog.compatibility_counts
    return CatalogStatistics(
        catalog=str(catalog.root),
        counts=dict(catalog.counts),
        validation_status={
            status: status_counts.get(status, 0)
            for status in sorted(VALIDATION_STATUS_VALUES)
        },
        runtime_engine=_sorted_counts(runtime_engine),
        gpu_model=_sorted_counts(gpu_model),
        quantization=_sorted_counts(quantization),
        performance_reference_measurement_type={
            name: measurement_type.get(name, 0) for name in _MEASUREMENT_TYPES
        },
        recipes_with_measured_performance=measured_recipes,
        recipes_without_measured_performance=len(results) - measured_recipes,
    )
