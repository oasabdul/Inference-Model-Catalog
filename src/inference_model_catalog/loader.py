"""YAML catalogue loading."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode

from .constants import (
    BENCHMARK_KIND,
    DIRECTORY_TO_KIND,
    KIND_TO_DIRECTORY,
    KINDS,
    MODEL_KIND,
    RECIPE_KIND,
    VALIDATION_STATUS_VALUES,
)
from .errors import CatalogNotFoundError
from .report import Issue


class UniqueKeyLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate mapping keys."""

    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict[Any, Any]:
        if isinstance(node, MappingNode):
            self.flatten_mapping(node)
        if not isinstance(node, MappingNode):
            raise ConstructorError(
                None, None, "expected a mapping node", getattr(node, "start_mark", None)
            )
        mapping: dict[Any, Any] = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            try:
                hash(key)
            except TypeError as exc:
                raise ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    "found an unhashable key",
                    key_node.start_mark,
                ) from exc
            if key in mapping:
                raise ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"found duplicate key {key!r}",
                    key_node.start_mark,
                )
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


@dataclass(frozen=True)
class CatalogRecord:
    """A raw catalogue record and its source file."""

    kind: str
    path: Path
    data: dict[str, Any]

    @property
    def record_id(self) -> str | None:
        metadata = self.data.get("metadata")
        if isinstance(metadata, dict):
            value = metadata.get("id")
            if isinstance(value, str):
                return value
        return None

    @property
    def name(self) -> str | None:
        metadata = self.data.get("metadata")
        if isinstance(metadata, dict):
            value = metadata.get("name")
            if isinstance(value, str):
                return value
        return None


@dataclass
class Catalog:
    """An in-memory catalogue loaded from a directory."""

    root: Path
    models: list[CatalogRecord] = field(default_factory=list)
    recipes: list[CatalogRecord] = field(default_factory=list)
    benchmarks: list[CatalogRecord] = field(default_factory=list)
    files_checked: int = 0
    load_errors: list[Issue] = field(default_factory=list)

    @property
    def all_records(self) -> list[CatalogRecord]:
        return [*self.models, *self.recipes, *self.benchmarks]

    @property
    def counts(self) -> dict[str, int]:
        return {
            "models": len(self.models),
            "recipes": len(self.recipes),
            "performance_references": len(self.benchmarks),
        }

    @property
    def compatibility_counts(self) -> dict[str, int]:
        counts = {status: 0 for status in VALIDATION_STATUS_VALUES}
        for recipe in self.recipes:
            spec = recipe.data.get("spec")
            validation = spec.get("validation") if isinstance(spec, dict) else None
            status = validation.get("status") if isinstance(validation, dict) else None
            if isinstance(status, str) and status in counts:
                counts[status] += 1
        return counts

    def relative_path(self, record: CatalogRecord) -> str:
        try:
            return str(record.path.relative_to(self.root))
        except ValueError:
            return str(record.path)

    def find_model(self, model_id: str) -> CatalogRecord | None:
        return _find_by_id(self.models, model_id)

    def find_recipe(self, recipe_id: str) -> CatalogRecord | None:
        return _find_by_id(self.recipes, recipe_id)

    def find_benchmark(self, benchmark_id: str) -> CatalogRecord | None:
        return _find_by_id(self.benchmarks, benchmark_id)

    def recipes_for_model(self, model_id: str) -> list[CatalogRecord]:
        result = []
        for recipe in self.recipes:
            metadata = recipe.data.get("metadata")
            if isinstance(metadata, dict) and metadata.get("model") == model_id:
                result.append(recipe)
        return sorted(result, key=lambda record: record.record_id or "")

    def benchmarks_for_recipe(self, recipe_id: str) -> list[CatalogRecord]:
        result = []
        for benchmark in self.benchmarks:
            spec = benchmark.data.get("spec")
            if isinstance(spec, dict) and spec.get("recipe_id") == recipe_id:
                result.append(benchmark)
        return sorted(result, key=lambda record: record.record_id or "")


def _find_by_id(records: list[CatalogRecord], record_id: str) -> CatalogRecord | None:
    for record in records:
        if record.record_id == record_id:
            return record
    return None


def _issue(code: str, message: str, file: str | None = None, path: str = "$") -> Issue:
    return Issue(severity="error", code=code, message=message, path=path, file=file)


def _parse_yaml(
    path: Path, display_path: str | None = None
) -> tuple[dict[str, Any] | None, Issue | None]:
    display = display_path or str(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, _issue("file_read_error", f"cannot read file: {exc}", display)
    except UnicodeDecodeError as exc:
        return None, _issue("file_encoding_error", f"file is not valid UTF-8: {exc}", display)

    try:
        data = yaml.load(text, Loader=UniqueKeyLoader)
    except yaml.YAMLError as exc:
        message = " ".join(str(exc).split())
        return None, _issue("yaml_parse_error", message, display)

    if data is None:
        return None, _issue("empty_document", "YAML document is empty", display)
    if not isinstance(data, dict):
        return None, _issue(
            "invalid_document", "YAML document must be a mapping at the top level", display
        )
    return data, None


def _record_from_file(
    path: Path,
    root: Path,
    expected_kind: str | None = None,
) -> tuple[CatalogRecord | None, Issue | None]:
    relative = str(path.relative_to(root)) if path.is_relative_to(root) else str(path)
    data, parse_error = _parse_yaml(path, relative)
    if parse_error is not None:
        return None, parse_error
    assert data is not None
    kind = data.get("kind")
    if not isinstance(kind, str) or not kind:
        return None, _issue("missing_kind", "record is missing a string kind", relative)
    if kind not in KINDS:
        return None, _issue(
            "unknown_kind",
            f"unsupported kind {kind!r}; expected one of {', '.join(KINDS)}",
            relative,
        )
    record = CatalogRecord(kind=kind, path=path, data=data)
    if expected_kind is not None and kind != expected_kind:
        return record, _issue(
            "kind_directory_mismatch",
            f"kind {kind!r} is stored under the {KIND_TO_DIRECTORY[expected_kind]}/ directory",
            relative,
            "kind",
        )
    return record, None


def _iter_yaml_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    files = [
        path
        for path in (*directory.rglob("*.yaml"), *directory.rglob("*.yml"))
        if not any(part.startswith(".") for part in path.relative_to(directory).parts)
    ]
    return sorted(set(files), key=lambda path: path.as_posix())


def load_catalog(root: Path) -> Catalog:
    """Load every YAML record under models/, recipes/, and benchmarks/."""

    root = root.expanduser().resolve()
    if not root.exists():
        raise CatalogNotFoundError(f"catalogue directory does not exist: {root}")
    if not root.is_dir():
        raise CatalogNotFoundError(f"catalogue path is not a directory: {root}")

    catalog = Catalog(root=root)
    if not (root / "models").is_dir():
        catalog.load_errors.append(
            Issue(
                severity="error",
                code="missing_models_directory",
                message="catalogue must contain a models/ directory",
                path="$",
            )
        )

    for directory_name, expected_kind in DIRECTORY_TO_KIND.items():
        directory = root / directory_name
        for path in _iter_yaml_files(directory):
            catalog.files_checked += 1
            record, issue = _record_from_file(path, root, expected_kind)
            if issue is not None:
                catalog.load_errors.append(issue)
            if record is None:
                continue
            if record.kind == MODEL_KIND:
                catalog.models.append(record)
            elif record.kind == RECIPE_KIND:
                catalog.recipes.append(record)
            elif record.kind == BENCHMARK_KIND:
                catalog.benchmarks.append(record)

    return catalog


def load_record_file(path: Path) -> tuple[CatalogRecord | None, list[Issue]]:
    """Load one record outside a full catalogue catalogue context."""

    path = path.expanduser().resolve()
    if not path.exists():
        raise CatalogNotFoundError(f"catalogue file does not exist: {path}")
    if not path.is_file():
        raise CatalogNotFoundError(f"catalogue path is not a file: {path}")
    data, parse_error = _parse_yaml(path, str(path))
    if parse_error is not None:
        return None, [parse_error]
    assert data is not None
    kind = data.get("kind")
    if not isinstance(kind, str) or not kind:
        return None, [_issue("missing_kind", "record is missing a string kind", str(path))]
    if kind not in KINDS:
        return None, [
            _issue(
                "unknown_kind",
                f"unsupported kind {kind!r}; expected one of {', '.join(KINDS)}",
                str(path),
            )
        ]
    return CatalogRecord(kind=kind, path=path, data=data), []