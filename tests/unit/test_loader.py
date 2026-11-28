"""YAML loader edge cases."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from inference_model_catalog.errors import CatalogNotFoundError
from inference_model_catalog.loader import load_catalog, load_record_file
from inference_model_catalog.validation import validate_catalog


def test_duplicate_yaml_keys_fail(tmp_path: Path) -> None:
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "duplicate.yaml").write_text(
        "kind: Model\nkind: Model\n", encoding="utf-8"
    )
    catalog = load_catalog(tmp_path)
    assert catalog.files_checked == 1
    assert catalog.load_errors[0].code == "yaml_parse_error"
    assert "duplicate key" in catalog.load_errors[0].message


def test_multiple_yaml_documents_fail(
    tmp_path: Path, make_model: Callable[..., dict[str, Any]]
) -> None:
    (tmp_path / "models").mkdir()
    text = "---\n" + yaml.safe_dump(make_model()) + "---\n" + yaml.safe_dump(make_model())
    (tmp_path / "models" / "multi.yaml").write_text(text, encoding="utf-8")
    catalog = load_catalog(tmp_path)
    assert catalog.load_errors[0].code == "yaml_parse_error"


def test_non_mapping_document_fails(tmp_path: Path) -> None:
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "list.yaml").write_text("- one\n- two\n", encoding="utf-8")
    catalog = load_catalog(tmp_path)
    assert catalog.load_errors[0].code == "invalid_document"


def test_empty_document_fails(tmp_path: Path) -> None:
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "empty.yaml").write_text("", encoding="utf-8")
    catalog = load_catalog(tmp_path)
    assert catalog.load_errors[0].code == "empty_document"


def test_missing_kind_fails(
    tmp_path: Path, make_model: Callable[..., dict[str, Any]]
) -> None:
    record = make_model()
    del record["kind"]
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "record.yaml").write_text(
        yaml.safe_dump(record), encoding="utf-8"
    )
    catalog = load_catalog(tmp_path)
    assert catalog.load_errors[0].code == "missing_kind"


def test_unknown_kind_fails(
    tmp_path: Path, make_model: Callable[..., dict[str, Any]]
) -> None:
    record = make_model()
    record["kind"] = "SomethingElse"
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "record.yaml").write_text(
        yaml.safe_dump(record), encoding="utf-8"
    )
    catalog = load_catalog(tmp_path)
    assert catalog.load_errors[0].code == "unknown_kind"


def test_kind_directory_mismatch_fails(
    tmp_path: Path, make_model: Callable[..., dict[str, Any]]
) -> None:
    (tmp_path / "models").mkdir()
    (tmp_path / "recipes").mkdir()
    (tmp_path / "recipes" / "model-in-recipes.yaml").write_text(
        yaml.safe_dump(make_model()), encoding="utf-8"
    )
    catalog = load_catalog(tmp_path)
    report = validate_catalog(catalog)
    assert not report.valid
    assert "kind_directory_mismatch" in [issue.code for issue in report.errors]


def test_yml_extension_and_hidden_files(
    tmp_path: Path, make_model: Callable[..., dict[str, Any]]
) -> None:
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "model.yml").write_text(
        yaml.safe_dump(make_model()), encoding="utf-8"
    )
    (tmp_path / "models" / ".hidden.yaml").write_text("not: valid", encoding="utf-8")
    catalog = load_catalog(tmp_path)
    assert catalog.files_checked == 1
    assert len(catalog.models) == 1
    assert catalog.load_errors == []


def test_missing_catalog_raises(tmp_path: Path) -> None:
    with pytest.raises(CatalogNotFoundError):
        load_catalog(tmp_path / "missing")


def test_load_record_file_unknown_kind(tmp_path: Path) -> None:
    path = tmp_path / "record.yaml"
    path.write_text("kind: Other\n", encoding="utf-8")
    record, issues = load_record_file(path)
    assert record is None
    assert issues[0].code == "unknown_kind"


def test_load_record_file_missing_raises(tmp_path: Path) -> None:
    with pytest.raises(CatalogNotFoundError):
        load_record_file(tmp_path / "missing.yaml")