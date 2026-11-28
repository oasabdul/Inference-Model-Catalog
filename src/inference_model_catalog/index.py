"""SQLite indexing and indexed search."""

from __future__ import annotations

import os
import sqlite3
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import __version__
from .constants import SERVICE_NAME
from .errors import IndexFormatError, IndexNotFoundError
from .loader import Catalog
from .search import RecipeResult, SearchFilters, metrics_have_values

INDEX_SCHEMA_VERSION = "1"


@dataclass(frozen=True)
class IndexStats:
    path: Path
    models: int
    recipes: int
    performance_references: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": str(self.path),
            "models": self.models,
            "recipes": self.recipes,
            "performance_references": self.performance_references,
        }


def _dig(data: Any, *keys: str) -> Any:
    current = data
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _create_schema(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE models (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            publisher TEXT NOT NULL,
            architecture TEXT NOT NULL,
            parameter_count INTEGER NOT NULL,
            expert_count INTEGER,
            context_length INTEGER NOT NULL,
            license TEXT NOT NULL,
            source TEXT NOT NULL,
            revision TEXT NOT NULL
        );

        CREATE TABLE recipes (
            id TEXT PRIMARY KEY,
            model_id TEXT NOT NULL REFERENCES models(id),
            name TEXT NOT NULL,
            runtime_engine TEXT NOT NULL,
            runtime_version TEXT NOT NULL,
            gpu_vendor TEXT NOT NULL,
            gpu_model TEXT NOT NULL,
            gpu_count INTEGER NOT NULL,
            gpu_memory_gb REAL NOT NULL,
            quantization TEXT NOT NULL,
            tensor_parallel_size INTEGER NOT NULL,
            pipeline_parallel_size INTEGER NOT NULL,
            max_model_len INTEGER NOT NULL,
            gpu_memory_utilization REAL NOT NULL,
            max_num_seqs INTEGER NOT NULL,
            validation_status TEXT NOT NULL,
            validation_evidence TEXT
        );

        CREATE TABLE compatibility (
            recipe_id TEXT PRIMARY KEY REFERENCES recipes(id),
            gpu_model TEXT NOT NULL,
            gpu_count INTEGER NOT NULL,
            gpu_memory_gb REAL NOT NULL,
            status TEXT NOT NULL,
            evidence TEXT,
            notes TEXT
        );

        CREATE TABLE performance (
            benchmark_id TEXT PRIMARY KEY,
            recipe_id TEXT NOT NULL REFERENCES recipes(id),
            measurement_type TEXT NOT NULL,
            has_values INTEGER NOT NULL CHECK (has_values IN (0, 1)),
            source TEXT
        );

        CREATE INDEX idx_models_name ON models(name);
        CREATE INDEX idx_recipes_model_id ON recipes(model_id);
        CREATE INDEX idx_recipes_runtime ON recipes(runtime_engine);
        CREATE INDEX idx_recipes_gpu ON recipes(gpu_model);
        CREATE INDEX idx_recipes_status ON recipes(validation_status);
        CREATE INDEX idx_performance_recipe ON performance(recipe_id);
        """
    )


def build_index(catalog: Catalog, path: Path) -> IndexStats:
    """Rebuild the SQLite index atomically from a validated catalog."""

    path = path.expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    os.close(fd)
    temp_path = Path(temp_name)
    connection: sqlite3.Connection | None = None

    try:
        connection = sqlite3.connect(temp_path)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = DELETE")
        _create_schema(connection)

        for model in catalog.models:
            if model.record_id is None:
                raise ValueError(f"cannot index model without id: {model.path}")
            connection.execute(
                """
                INSERT INTO models (
                    id, name, publisher, architecture, parameter_count, expert_count,
                    context_length, license, source, revision
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    model.record_id,
                    model.name or "",
                    _dig(model.data, "metadata", "publisher") or "",
                    _dig(model.data, "spec", "architecture") or "",
                    _dig(model.data, "spec", "parameter_count") or 0,
                    _dig(model.data, "spec", "expert_count"),
                    _dig(model.data, "spec", "context_length") or 0,
                    _dig(model.data, "spec", "license") or "",
                    _dig(model.data, "spec", "source") or "",
                    _dig(model.data, "spec", "revision") or "",
                ),
            )

        for recipe in catalog.recipes:
            if recipe.record_id is None:
                raise ValueError(f"cannot index recipe without id: {recipe.path}")
            model_id = _dig(recipe.data, "metadata", "model")
            if not isinstance(model_id, str):
                raise ValueError(f"recipe {recipe.record_id} has no model id")
            limitations = _dig(recipe.data, "spec", "limitations")
            notes = "\n".join(limitations) if isinstance(limitations, list) else None
            connection.execute(
                """
                INSERT INTO recipes (
                    id, model_id, name, runtime_engine, runtime_version, gpu_vendor,
                    gpu_model, gpu_count, gpu_memory_gb, quantization,
                    tensor_parallel_size, pipeline_parallel_size, max_model_len,
                    gpu_memory_utilization, max_num_seqs, validation_status,
                    validation_evidence
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    recipe.record_id,
                    model_id,
                    recipe.name or "",
                    _dig(recipe.data, "spec", "runtime", "engine") or "",
                    _dig(recipe.data, "spec", "runtime", "version") or "",
                    _dig(recipe.data, "spec", "hardware", "vendor") or "",
                    _dig(recipe.data, "spec", "hardware", "gpu_model") or "",
                    _dig(recipe.data, "spec", "hardware", "gpu_count") or 0,
                    float(_dig(recipe.data, "spec", "hardware", "gpu_memory_gb") or 0),
                    _dig(recipe.data, "spec", "deployment", "quantization") or "",
                    _dig(recipe.data, "spec", "deployment", "tensor_parallel_size") or 0,
                    _dig(recipe.data, "spec", "deployment", "pipeline_parallel_size") or 0,
                    _dig(recipe.data, "spec", "deployment", "max_model_len") or 0,
                    float(_dig(recipe.data, "spec", "deployment", "gpu_memory_utilization") or 0),
                    _dig(recipe.data, "spec", "deployment", "max_num_seqs") or 0,
                    _dig(recipe.data, "spec", "validation", "status") or "",
                    _dig(recipe.data, "spec", "validation", "evidence"),
                ),
            )
            connection.execute(
                """
                INSERT INTO compatibility (
                    recipe_id, gpu_model, gpu_count, gpu_memory_gb, status, evidence, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    recipe.record_id,
                    _dig(recipe.data, "spec", "hardware", "gpu_model") or "",
                    _dig(recipe.data, "spec", "hardware", "gpu_count") or 0,
                    float(_dig(recipe.data, "spec", "hardware", "gpu_memory_gb") or 0),
                    _dig(recipe.data, "spec", "validation", "status") or "",
                    _dig(recipe.data, "spec", "validation", "evidence"),
                    notes,
                ),
            )

        for benchmark in catalog.benchmarks:
            if benchmark.record_id is None:
                raise ValueError(f"cannot index performance reference without id: {benchmark.path}")
            metrics = _dig(benchmark.data, "spec", "metrics")
            connection.execute(
                """
                INSERT INTO performance (
                    benchmark_id, recipe_id, measurement_type, has_values, source
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    benchmark.record_id,
                    _dig(benchmark.data, "spec", "recipe_id") or "",
                    _dig(benchmark.data, "spec", "measurement_type") or "",
                    1 if metrics_have_values(metrics) else 0,
                    _dig(benchmark.data, "spec", "source"),
                ),
            )

        meta = {
            "schema_version": INDEX_SCHEMA_VERSION,
            "service": SERVICE_NAME,
            "catalog_version": __version__,
            "built_at": _utc_now(),
            "catalog_root": str(catalog.root),
            "models": str(len(catalog.models)),
            "recipes": str(len(catalog.recipes)),
            "performance_references": str(len(catalog.benchmarks)),
        }
        connection.executemany(
            "INSERT INTO meta (key, value) VALUES (?, ?)", sorted(meta.items())
        )
        connection.commit()
        connection.close()
        connection = None
        os.replace(temp_path, path)
    except Exception:
        if connection is not None:
            connection.close()
        temp_path.unlink(missing_ok=True)
        raise

    return IndexStats(
        path=path,
        models=len(catalog.models),
        recipes=len(catalog.recipes),
        performance_references=len(catalog.benchmarks),
    )


def _row_to_result(row: sqlite3.Row) -> RecipeResult:
    return RecipeResult(
        recipe_id=row["id"],
        recipe_name=row["name"],
        model_id=row["model_id"],
        model_name=row["model_name"],
        publisher=row["publisher"],
        runtime_engine=row["runtime_engine"],
        runtime_version=row["runtime_version"],
        gpu_vendor=row["gpu_vendor"],
        gpu_model=row["gpu_model"],
        gpu_count=row["gpu_count"],
        gpu_memory_gb=row["gpu_memory_gb"],
        quantization=row["quantization"],
        tensor_parallel_size=row["tensor_parallel_size"],
        pipeline_parallel_size=row["pipeline_parallel_size"],
        max_model_len=row["max_model_len"],
        validation_status=row["validation_status"],
        measured_performance=bool(row["measured_performance"]),
        estimated_performance=bool(row["estimated_performance"]),
        performance_reference_count=row["performance_reference_count"],
    )


class CatalogIndex:
    """Read-only access to a built catalogue index."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path).expanduser().resolve()

    def _connect(self) -> sqlite3.Connection:
        if not self.path.is_file():
            raise IndexNotFoundError(f"catalogue index does not exist: {self.path}")
        connection: sqlite3.Connection | None = None
        try:
            connection = sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                "SELECT value FROM meta WHERE key = 'schema_version'"
            ).fetchone()
        except sqlite3.DatabaseError as exc:
            if connection is not None:
                connection.close()
            raise IndexFormatError(f"cannot read catalogue index: {exc}") from exc
        if row is None or row["value"] != INDEX_SCHEMA_VERSION:
            connection.close()
            raise IndexFormatError(
                f"catalogue index schema version is not {INDEX_SCHEMA_VERSION}; rebuild it"
            )
        return connection

    def search(self, filters: SearchFilters) -> list[RecipeResult]:
        """Search the index using the same semantics as in-memory search."""

        filters = filters.normalized()
        connection = self._connect()
        try:
            clauses: list[str] = []
            parameters: list[Any] = []
            if filters.model:
                clauses.append(
                    "(instr(lower(r.model_id), lower(?)) > 0"
                    " OR instr(lower(m.name), lower(?)) > 0"
                    " OR instr(lower(m.publisher), lower(?)) > 0)"
                )
                parameters.extend([filters.model, filters.model, filters.model])
            if filters.gpu:
                clauses.append("instr(lower(r.gpu_model), lower(?)) > 0")
                parameters.append(filters.gpu)
            if filters.gpu_count is not None:
                clauses.append("r.gpu_count = ?")
                parameters.append(filters.gpu_count)
            if filters.runtime:
                clauses.append("lower(r.runtime_engine) = lower(?)")
                parameters.append(filters.runtime)
            if filters.quantization:
                clauses.append("lower(r.quantization) = lower(?)")
                parameters.append(filters.quantization)
            if filters.context is not None:
                clauses.append("r.max_model_len >= ?")
                parameters.append(filters.context)
            if filters.status:
                clauses.append("lower(r.validation_status) = lower(?)")
                parameters.append(filters.status)

            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            query = f"""
                SELECT
                    r.id,
                    r.name,
                    r.model_id,
                    m.name AS model_name,
                    m.publisher,
                    r.runtime_engine,
                    r.runtime_version,
                    r.gpu_vendor,
                    r.gpu_model,
                    r.gpu_count,
                    r.gpu_memory_gb,
                    r.quantization,
                    r.tensor_parallel_size,
                    r.pipeline_parallel_size,
                    r.max_model_len,
                    r.validation_status,
                    EXISTS(
                        SELECT 1 FROM performance p
                        WHERE p.recipe_id = r.id
                          AND p.measurement_type = 'measured'
                          AND p.has_values = 1
                    ) AS measured_performance,
                    EXISTS(
                        SELECT 1 FROM performance p
                        WHERE p.recipe_id = r.id
                          AND p.measurement_type = 'estimated'
                          AND p.has_values = 1
                    ) AS estimated_performance,
                    (
                        SELECT COUNT(*) FROM performance p WHERE p.recipe_id = r.id
                    ) AS performance_reference_count
                FROM recipes r
                JOIN models m ON m.id = r.model_id
                {where}
                ORDER BY r.model_id, r.id
            """
            rows = connection.execute(query, parameters).fetchall()
            return [_row_to_result(row) for row in rows]
        except sqlite3.DatabaseError as exc:
            raise IndexFormatError(f"cannot query catalogue index: {exc}") from exc
        finally:
            connection.close()

    def counts(self) -> dict[str, int]:
        connection = self._connect()
        try:
            models = connection.execute("SELECT COUNT(*) FROM models").fetchone()[0]
            recipes = connection.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
            performance = connection.execute("SELECT COUNT(*) FROM performance").fetchone()[0]
            return {
                "models": models,
                "recipes": recipes,
                "performance_references": performance,
            }
        finally:
            connection.close()