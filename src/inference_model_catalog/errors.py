"""Catalogue-specific exceptions."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .report import ValidationReport


class CatalogError(Exception):
    """Base class for expected catalogue errors."""


class CatalogNotFoundError(CatalogError):
    """The requested catalogue directory or file does not exist."""


class CatalogValidationError(CatalogError):
    """The catalogue failed schema or cross-file validation."""

    def __init__(self, report: ValidationReport) -> None:
        self.report = report
        super().__init__(
            f"catalogue validation failed with {report.error_count} error(s)"
            f" and {report.warning_count} warning(s)"
        )


class RecordNotFoundError(CatalogError):
    """A requested model or recipe does not exist."""


class IndexNotFoundError(CatalogError):
    """A SQLite index file does not exist."""


class IndexFormatError(CatalogError):
    """A SQLite index has an unsupported or corrupt schema version."""


class ConfigurationError(CatalogError):
    """An environment or command-line configuration value is invalid."""


class TemplateError(CatalogError):
    """A schema-valid recipe template could not be produced."""


def format_path(path: Path) -> str:
    """Return a stable, user-facing path."""

    try:
        return str(path.resolve())
    except OSError:
        return str(path)