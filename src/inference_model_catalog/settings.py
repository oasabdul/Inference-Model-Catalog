"""CLI and service configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .constants import SERVICE_NAME
from .errors import ConfigurationError


def _env_value(name: str) -> str | None:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return None
    return value.strip()


def _env_int(name: str, default: int) -> int:
    raw = _env_value(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigurationError(f"{name} must be an integer, got {raw!r}") from exc


def _resolve_path(value: str | Path | None, base: Path | None = None) -> Path | None:
    if value is None:
        return None
    path = Path(value).expanduser()
    if not path.is_absolute() and base is not None:
        path = base / path
    return path.resolve()


def default_catalog_dir() -> Path:
    """Resolve the catalogue directory without requiring one to exist."""

    env_value = _env_value("CATALOG_DIR")
    if env_value is not None:
        return _resolve_path(env_value) or Path.cwd()

    cwd_catalog = Path.cwd() / "catalog"
    if cwd_catalog.is_dir():
        return cwd_catalog.resolve()

    checkout_catalog = Path(__file__).resolve().parents[2] / "catalog"
    if checkout_catalog.is_dir():
        return checkout_catalog

    return cwd_catalog.resolve()


def default_database(catalog_dir: Path) -> Path:
    env_value = _env_value("CATALOG_DATABASE")
    resolved = _resolve_path(env_value) if env_value is not None else None
    return resolved or (catalog_dir / ".index" / "catalog.sqlite3")


def database_from_environment(catalog_dir: Path) -> Path | None:
    """Return CATALOG_DATABASE when explicitly set; serve defaults to memory otherwise."""

    env_value = _env_value("CATALOG_DATABASE")
    if env_value is None:
        return None
    return _resolve_path(env_value)


@dataclass(frozen=True)
class Settings:
    """Resolved CLI/env settings. CLI flags take precedence over environment values."""

    catalog_dir: Path
    database: Path
    host: str = "127.0.0.1"
    port: int = 8082
    log_level: str = "info"
    log_format: str = "json"
    max_body_bytes: int = 1_048_576
    timeout_keep_alive_seconds: int = 5
    graceful_shutdown_seconds: int = 10

    @property
    def service_name(self) -> str:
        return SERVICE_NAME

    @classmethod
    def from_cli(cls, catalog: Path | None = None) -> Settings:
        if catalog is None:
            catalog_dir = default_catalog_dir()
        else:
            resolved = _resolve_path(catalog)
            if resolved is None:
                raise ConfigurationError("catalogue path could not be resolved")
            catalog_dir = resolved

        host = _env_value("CATALOG_HOST") or "127.0.0.1"
        port = _env_int("CATALOG_PORT", 8082)
        if not 1 <= port <= 65535:
            raise ConfigurationError("CATALOG_PORT must be between 1 and 65535")

        log_level = (
            _env_value("CATALOG_LOG_LEVEL") or _env_value("PAI_LOG_LEVEL") or "info"
        ).lower()
        if log_level not in {"debug", "info", "warning", "error"}:
            raise ConfigurationError(
                "CATALOG_LOG_LEVEL/PAI_LOG_LEVEL must be debug, info, warning, or error"
            )
        log_format = (
            _env_value("CATALOG_LOG_FORMAT") or _env_value("PAI_LOG_FORMAT") or "json"
        ).lower()
        if log_format not in {"json", "text"}:
            raise ConfigurationError("CATALOG_LOG_FORMAT/PAI_LOG_FORMAT must be json or text")

        max_body_bytes = _env_int("CATALOG_MAX_BODY_BYTES", 1_048_576)
        if max_body_bytes < 1:
            raise ConfigurationError("CATALOG_MAX_BODY_BYTES must be positive")
        keep_alive = _env_int("CATALOG_TIMEOUT_KEEP_ALIVE_SECONDS", 5)
        graceful = _env_int("CATALOG_GRACEFUL_SHUTDOWN_SECONDS", 10)
        if keep_alive < 1 or graceful < 1:
            raise ConfigurationError("service timeouts must be positive")

        return cls(
            catalog_dir=catalog_dir,
            database=default_database(catalog_dir),
            host=host,
            port=port,
            log_level=log_level,
            log_format=log_format,
            max_body_bytes=max_body_bytes,
            timeout_keep_alive_seconds=keep_alive,
            graceful_shutdown_seconds=graceful,
        )