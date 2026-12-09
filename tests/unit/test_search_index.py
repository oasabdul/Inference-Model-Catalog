"""In-memory search and SQLite index tests."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from inference_model_catalog.errors import IndexFormatError, IndexNotFoundError
from inference_model_catalog.index import INDEX_SCHEMA_VERSION, CatalogIndex, build_index
from inference_model_catalog.loader import Catalog, load_catalog
from inference_model_catalog.search import SearchFilters, search_catalog


def _ids(results: list[Any]) -> list[str]:
    return [result.recipe_id for result in results]


def _assert_match(
    catalog: Catalog, filters: SearchFilters, expected: list[str]
) -> None:
    assert _ids(search_catalog(catalog, filters)) == expected


def test_model_filter_is_case_insensitive(seed_catalog: Catalog) -> None:
    _assert_match(
        seed_catalog,
        SearchFilters(model="QWEN"),
        ["qwen2.5-7b-vllm-rtx-pro-6000", "qwen2.5-coder-7b-sglang-2x-rtx-4090"],
    )


def test_gpu_filter_is_case_insensitive(seed_catalog: Catalog) -> None:
    _assert_match(
        seed_catalog,
        SearchFilters(gpu="rtx pro"),
        ["qwen2.5-7b-vllm-rtx-pro-6000"],
    )
    _assert_match(
        seed_catalog,
        SearchFilters(gpu="4090"),
        ["qwen2.5-coder-7b-sglang-2x-rtx-4090"],
    )


def test_gpu_count_filter(seed_catalog: Catalog) -> None:
    results = search_catalog(seed_catalog, SearchFilters(gpu_count=1))
    assert len(results) == 3
    assert all(result.gpu_count == 1 for result in results)


def test_runtime_filter(seed_catalog: Catalog) -> None:
    assert len(search_catalog(seed_catalog, SearchFilters(runtime="vllm"))) == 3
    assert _ids(
        search_catalog(seed_catalog, SearchFilters(runtime="SGLANG"))
    ) == ["qwen2.5-coder-7b-sglang-2x-rtx-4090"]


def test_quantization_filter(seed_catalog: Catalog) -> None:
    assert len(search_catalog(seed_catalog, SearchFilters(quantization="bf16"))) == 4
    assert search_catalog(seed_catalog, SearchFilters(quantization="int8")) == []


def test_minimum_context_filter(seed_catalog: Catalog) -> None:
    results = search_catalog(seed_catalog, SearchFilters(context=32768))
    assert len(results) == 3
    assert all(result.max_model_len >= 32768 for result in results)


def test_status_filter(seed_catalog: Catalog) -> None:
    assert len(search_catalog(seed_catalog, SearchFilters(status="untested"))) == 2
    assert (
        len(search_catalog(seed_catalog, SearchFilters(status="expected_compatible")))
        == 2
    )
    assert search_catalog(seed_catalog, SearchFilters(status="confirmed_tested")) == []


def test_combined_filters(seed_catalog: Catalog) -> None:
    _assert_match(
        seed_catalog,
        SearchFilters(model="qwen", runtime="sglang"),
        ["qwen2.5-coder-7b-sglang-2x-rtx-4090"],
    )
    _assert_match(
        seed_catalog,
        SearchFilters(gpu="4090", status="expected_compatible"),
        ["qwen2.5-coder-7b-sglang-2x-rtx-4090"],
    )
    _assert_match(
        seed_catalog,
        SearchFilters(gpu_count=2, quantization="bf16"),
        ["qwen2.5-coder-7b-sglang-2x-rtx-4090"],
    )
    assert len(
        search_catalog(
            seed_catalog, SearchFilters(context=32768, runtime="vllm")
        )
    ) == 3


def test_empty_result(seed_catalog: Catalog) -> None:
    assert search_catalog(seed_catalog, SearchFilters(model="does-not-exist")) == []


def test_results_report_performance_honestly(seed_catalog: Catalog) -> None:
    results = search_catalog(seed_catalog, SearchFilters(model="Qwen/Qwen2.5-7B"))
    assert len(results) == 1
    result = results[0]
    assert result.measured_performance is False
    assert result.estimated_performance is False
    assert result.performance_reference_count == 1
    assert result.validation_status == "expected_compatible"
    payload = result.to_dict()
    assert payload["runtime"]["engine"] == "vllm"
    assert payload["hardware"]["gpu_count"] == 1
    assert payload["deployment"]["max_model_len"] == 32768


def test_index_build_and_counts(
    seed_catalog: Catalog, tmp_path: Path
) -> None:
    path = tmp_path / "indexes" / "catalog.sqlite3"
    stats = build_index(seed_catalog, path)
    assert stats.models == 6
    assert stats.recipes == 4
    assert stats.performance_references == 1
    assert path.is_file()

    connection = sqlite3.connect(path)
    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert {"models", "recipes", "compatibility", "performance", "meta"} <= tables
        assert connection.execute("SELECT COUNT(*) FROM models").fetchone()[0] == 6
        assert connection.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] == 4
        assert connection.execute("SELECT COUNT(*) FROM compatibility").fetchone()[0] == 4
        assert connection.execute("SELECT COUNT(*) FROM performance").fetchone()[0] == 1
        version = connection.execute(
            "SELECT value FROM meta WHERE key = 'schema_version'"
        ).fetchone()[0]
        assert version == INDEX_SCHEMA_VERSION
    finally:
        connection.close()

    index = CatalogIndex(path)
    assert index.counts() == {
        "models": 6,
        "recipes": 4,
        "performance_references": 1,
    }


def test_index_and_memory_search_are_equivalent(
    seed_catalog: Catalog, tmp_path: Path
) -> None:
    path = tmp_path / "catalog.sqlite3"
    build_index(seed_catalog, path)
    index = CatalogIndex(path)

    filters_list = [
        SearchFilters(),
        SearchFilters(model="Qwen"),
        SearchFilters(gpu="rtx"),
        SearchFilters(gpu_count=1),
        SearchFilters(runtime="vllm"),
        SearchFilters(quantization="bf16"),
        SearchFilters(context=32768),
        SearchFilters(status="untested"),
        SearchFilters(model="qwen", runtime="sglang"),
        SearchFilters(model="missing"),
    ]
    for filters in filters_list:
        memory = search_catalog(seed_catalog, filters)
        indexed = index.search(filters)
        assert indexed == memory, filters


def test_index_search_exposes_measured_flag(
    tmp_path: Path,
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
    make_benchmark: Callable[..., dict[str, Any]],
) -> None:
    benchmark_id = "bench_" + "b" * 32
    recipe = make_recipe(performance_references=[benchmark_id])
    benchmark = make_benchmark(
        benchmark_id=benchmark_id,
        measurement_type="measured",
        source="https://example.com/run",
        metrics={
            "output_tokens_per_second": 99.0,
            "ttft_p50_seconds": None,
            "ttft_p95_seconds": None,
            "e2e_latency_p95_seconds": None,
            "requests_per_second": None,
        },
    )
    root = write_catalog(models=[make_model()], recipes=[recipe], benchmarks=[benchmark])
    catalog = load_catalog(root)
    index_path = tmp_path / "measured.sqlite3"
    build_index(catalog, index_path)
    result = CatalogIndex(index_path).search(SearchFilters())[0]
    assert result.measured_performance is True
    assert result.estimated_performance is False
    assert result.performance_reference_count == 1


def test_index_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(IndexNotFoundError):
        CatalogIndex(tmp_path / "missing.sqlite3").search(SearchFilters())


def test_index_corrupt_file_raises(tmp_path: Path) -> None:
    path = tmp_path / "corrupt.sqlite3"
    path.write_text("not a sqlite database", encoding="utf-8")
    with pytest.raises(IndexFormatError):
        CatalogIndex(path).search(SearchFilters())


def test_index_rejects_unsupported_schema_version(
    seed_catalog: Catalog, tmp_path: Path
) -> None:
    path = tmp_path / "catalog.sqlite3"
    build_index(seed_catalog, path)
    connection = sqlite3.connect(path)
    try:
        connection.execute(
            "UPDATE meta SET value = '999' WHERE key = 'schema_version'"
        )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(IndexFormatError, match="schema version"):
        CatalogIndex(path).search(SearchFilters())


def test_index_rebuild_is_atomic(seed_catalog: Catalog, tmp_path: Path) -> None:
    path = tmp_path / "catalog.sqlite3"
    build_index(seed_catalog, path)
    build_index(seed_catalog, path)
    assert CatalogIndex(path).counts()["models"] == 6
    assert not list(tmp_path.glob("*.tmp"))


def test_filters_normalize_whitespace() -> None:
    filters = SearchFilters(model="  Qwen  ", gpu="  ", runtime=" VLLM ")
    normalized = filters.normalized()
    assert normalized.model == "Qwen"
    assert normalized.gpu is None
    assert normalized.runtime == "VLLM"