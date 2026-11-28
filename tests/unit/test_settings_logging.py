"""Configuration precedence and log formatting tests."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from inference_model_catalog.errors import ConfigurationError
from inference_model_catalog.logging_config import JsonFormatter, TextFormatter
from inference_model_catalog.settings import Settings, default_database


@pytest.fixture(autouse=True)
def clear_catalog_env(monkeypatch: Any) -> None:
    for name in (
        "CATALOG_DIR",
        "CATALOG_DATABASE",
        "CATALOG_HOST",
        "CATALOG_PORT",
        "CATALOG_LOG_LEVEL",
        "CATALOG_LOG_FORMAT",
        "CATALOG_MAX_BODY_BYTES",
        "PAI_LOG_LEVEL",
        "PAI_LOG_FORMAT",
    ):
        monkeypatch.delenv(name, raising=False)


def test_defaults(tmp_path: Path) -> None:
    catalog = tmp_path / "catalog"
    settings = Settings.from_cli(catalog)
    assert settings.catalog_dir == catalog.resolve()
    assert settings.host == "127.0.0.1"
    assert settings.port == 8080
    assert settings.log_level == "info"
    assert settings.log_format == "json"
    assert settings.max_body_bytes == 1_048_576


def test_environment_values(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setenv("CATALOG_HOST", "0.0.0.0")
    monkeypatch.setenv("CATALOG_PORT", "8090")
    monkeypatch.setenv("CATALOG_LOG_LEVEL", "debug")
    monkeypatch.setenv("CATALOG_LOG_FORMAT", "text")
    monkeypatch.setenv("CATALOG_MAX_BODY_BYTES", "2048")
    settings = Settings.from_cli(tmp_path / "catalog")
    assert settings.host == "0.0.0.0"
    assert settings.port == 8090
    assert settings.log_level == "debug"
    assert settings.log_format == "text"
    assert settings.max_body_bytes == 2048


def test_explicit_cli_catalog_wins_over_environment(
    tmp_path: Path, monkeypatch: Any
) -> None:
    monkeypatch.setenv("CATALOG_DIR", str(tmp_path / "from-env"))
    cli_path = tmp_path / "from-cli"
    assert Settings.from_cli(cli_path).catalog_dir == cli_path.resolve()


def test_pai_log_fallback(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setenv("PAI_LOG_LEVEL", "warning")
    monkeypatch.setenv("PAI_LOG_FORMAT", "text")
    settings = Settings.from_cli(tmp_path / "catalog")
    assert settings.log_level == "warning"
    assert settings.log_format == "text"


@pytest.mark.parametrize("port", ["0", "65536", "not-an-int"])
def test_invalid_port(port: str, tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setenv("CATALOG_PORT", port)
    with pytest.raises(ConfigurationError):
        Settings.from_cli(tmp_path / "catalog")


def test_invalid_log_format(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setenv("CATALOG_LOG_FORMAT", "xml")
    with pytest.raises(ConfigurationError):
        Settings.from_cli(tmp_path / "catalog")


def test_database_environment_and_default(tmp_path: Path, monkeypatch: Any) -> None:
    catalog = tmp_path / "catalog"
    assert default_database(catalog) == catalog / ".index" / "catalog.sqlite3"
    monkeypatch.setenv("CATALOG_DATABASE", str(tmp_path / "custom.sqlite3"))
    assert default_database(catalog) == (tmp_path / "custom.sqlite3").resolve()


def test_json_formatter_fields() -> None:
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello %s",
        args=("world",),
        exc_info=None,
    )
    record.request_id = "req_" + "a" * 32
    payload = json.loads(JsonFormatter().format(record))
    assert payload["level"] == "info"
    assert payload["service"] == "inference-model-catalog"
    assert payload["version"] == "0.1.0"
    assert payload["message"] == "hello world"
    assert payload["request_id"] == "req_" + "a" * 32
    assert payload["timestamp"].endswith("Z")


def test_text_formatter() -> None:
    record = logging.LogRecord(
        name="test",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg="careful",
        args=(),
        exc_info=None,
    )
    assert "warning careful" in TextFormatter().format(record)