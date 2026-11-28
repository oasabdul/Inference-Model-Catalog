"""Validation issue and report types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Severity = Literal["error", "warning"]


@dataclass(frozen=True)
class Issue:
    """A single validation finding."""

    severity: Severity
    code: str
    message: str
    path: str = "$"
    file: str | None = None

    def to_dict(self) -> dict[str, str]:
        payload = {
            "code": self.code,
            "message": self.message,
            "path": self.path,
        }
        if self.file is not None:
            payload["file"] = self.file
        return payload

    def display(self) -> str:
        location = self.file or "<catalogue>"
        return f"{location}:{self.path}: {self.message} [{self.code}]"


@dataclass
class ValidationReport:
    """Deterministic result of schema and cross-file validation."""

    catalog: str
    scope: str = "catalog"
    files_checked: int = 0
    counts: dict[str, int] = field(default_factory=dict)
    compatibility: dict[str, int] = field(default_factory=dict)
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.errors

    @property
    def error_count(self) -> int:
        return len(self.errors)

    @property
    def warning_count(self) -> int:
        return len(self.warnings)

    def to_dict(self) -> dict[str, Any]:
        def sort_key(issue: Issue) -> tuple[str, str, str, str]:
            return (issue.file or "", issue.path, issue.code, issue.message)

        return {
            "valid": self.valid,
            "scope": self.scope,
            "catalog": self.catalog,
            "files_checked": self.files_checked,
            "counts": dict(sorted(self.counts.items())),
            "compatibility": dict(sorted(self.compatibility.items())),
            "errors": [issue.to_dict() for issue in sorted(self.errors, key=sort_key)],
            "warnings": [issue.to_dict() for issue in sorted(self.warnings, key=sort_key)],
        }