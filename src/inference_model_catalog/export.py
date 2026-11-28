"""Catalogue export as one YAML or JSON document."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import yaml

from . import __version__
from .constants import API_VERSION, SERVICE_NAME
from .loader import Catalog

ExportFormat = Literal["yaml", "json"]


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sorted_records(records: list[Any]) -> list[dict[str, Any]]:
    return sorted((record.data for record in records), key=lambda data: data["metadata"]["id"])


def build_export(catalog: Catalog, exported_at: str | None = None) -> dict[str, Any]:
    """Build the export envelope. Records are sorted by canonical id."""

    timestamp = exported_at or _utc_now()
    return {
        "apiVersion": API_VERSION,
        "kind": "CatalogExport",
        "metadata": {
            "name": SERVICE_NAME,
            "version": __version__,
            "exported_at": timestamp,
            "counts": catalog.counts,
        },
        "spec": {
            "models": _sorted_records(catalog.models),
            "recipes": _sorted_records(catalog.recipes),
            "performance_references": _sorted_records(catalog.benchmarks),
        },
    }


def dump_export(export: dict[str, Any], export_format: ExportFormat) -> str:
    """Serialize an export document. YAML output ends with one newline."""

    if export_format == "json":
        return json.dumps(export, indent=2, ensure_ascii=False) + "\n"
    if export_format == "yaml":
        return yaml.safe_dump(
            export,
            sort_keys=False,
            allow_unicode=True,
            default_flow_style=False,
            width=100,
        )
    raise ValueError(f"unsupported export format: {export_format!r}")


def write_export(catalog: Catalog, export_format: ExportFormat, output: Path) -> str:
    """Write an export to a file and return the rendered text."""

    text = dump_export(build_export(catalog), export_format)
    output = output.expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8")
    return text