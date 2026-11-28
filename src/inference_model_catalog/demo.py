"""Deterministic offline demonstration of the catalogue tooling."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from rich.console import Console

from . import __version__
from .errors import CatalogValidationError
from .export import build_export, dump_export
from .index import CatalogIndex, build_index
from .loader import load_catalog
from .search import SearchFilters, search_catalog
from .template import generate_recipe_template
from .validation import validate_catalog


def run_demo(catalog_dir: Path, console: Console | None = None) -> dict[str, Any]:
    """Validate, search, index, template, export, and call the API in-process."""

    console = console or Console(highlight=False, markup=False, width=120)
    catalog = load_catalog(catalog_dir)
    report = validate_catalog(catalog)
    if not report.valid:
        for error in report.errors:
            console.print(f"ERROR {error.display()}")
        raise CatalogValidationError(report)

    counts = catalog.counts
    console.print(f"inference-model-catalog demo {__version__}")
    console.print(f"Catalogue: {catalog.root}")
    console.print("")
    console.print("1. Validation")
    console.print(
        f"   models: {counts['models']}, recipes: {counts['recipes']},"
        f" performance references: {counts['performance_references']}"
    )
    console.print("   result: valid, 0 errors")

    statuses = catalog.compatibility_counts
    console.print("2. Compatibility statuses")
    for status, count in statuses.items():
        console.print(f"   {status}: {count}")

    measured = 0
    estimated_with_values = 0
    for benchmark in catalog.benchmarks:
        spec = benchmark.data.get("spec")
        if not isinstance(spec, dict):
            continue
        metrics = spec.get("metrics")
        if not isinstance(metrics, dict):
            metrics = {}
        values = [
            value
            for value in metrics.values()
            if isinstance(value, (int, float)) and not isinstance(value, bool)
        ]
        if spec.get("measurement_type") == "measured" and values:
            measured += 1
        if spec.get("measurement_type") == "estimated" and values:
            estimated_with_values += 1
    console.print(
        f"   performance references with values: measured={measured},"
        f" estimated={estimated_with_values}"
    )

    qwen = search_catalog(catalog, SearchFilters(model="Qwen"))
    rtx_4090 = search_catalog(catalog, SearchFilters(gpu="4090"))
    console.print("3. In-memory search")
    console.print(f"   model='Qwen': {len(qwen)} recipe(s)")
    console.print(f"   gpu='4090': {len(rtx_4090)} recipe(s)")

    with tempfile.TemporaryDirectory(prefix="model-catalog-demo-") as temp_dir:
        index_path = Path(temp_dir) / "catalog.sqlite3"
        stats = build_index(catalog, index_path)
        index = CatalogIndex(index_path)
        indexed = index.search(SearchFilters(gpu="4090"))
        console.print("4. SQLite index")
        console.print(
            f"   indexed {stats.models} models, {stats.recipes} recipes,"
            f" {stats.performance_references} performance references"
        )
        console.print(
            f"   indexed gpu='4090': {len(indexed)} recipe(s);"
            f" tables: models, recipes, compatibility, performance"
        )

    template = generate_recipe_template(catalog, "Qwen/Qwen2.5-7B-Instruct@main")
    console.print("5. Recipe template")
    console.print(
        f"   generated {template.recipe_id}: schema-valid,"
        f" validation.status={template.recipe['spec']['validation']['status']}"
    )

    export_document = build_export(catalog)
    yaml_text = dump_export(export_document, "yaml")
    console.print("6. Export")
    console.print(
        f"   kind={export_document['kind']}, yaml bytes={len(yaml_text)};"
        " records sorted by id"
    )

    try:
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            from fastapi.testclient import TestClient

        from .api import create_app
    except ImportError:  # pragma: no cover - only when dev extras are absent
        console.print("7. API")
        console.print("   skipped: install the dev extra (httpx) to exercise the API")
    else:
        app = create_app(catalog_dir)
        with TestClient(app) as client:
            health = client.get("/health")
            models = client.get("/v1/models")
            api_search = client.get("/v1/search", params={"gpu": "4090"})
        if health.status_code != 200 or models.status_code != 200 or api_search.status_code != 200:
            raise RuntimeError("in-process API demo failed")
        console.print("7. API")
        console.print(
            f"   /health: {health.json()['status']};"
            f" /v1/models: {models.json()['count']};"
            f" /v1/search?gpu=4090: {api_search.json()['count']}"
        )

    console.print("")
    console.print("Demo complete: offline, no GPU, no model downloads.")
    return {
        "counts": counts,
        "compatibility": statuses,
        "measured_performance_references": measured,
        "qwen_search_results": len(qwen),
        "rtx_4090_search_results": len(rtx_4090),
        "template_id": template.recipe_id,
        "export_kind": export_document["kind"],
    }