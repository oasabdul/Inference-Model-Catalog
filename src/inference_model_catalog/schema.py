"""JSON Schema loading and per-record validation."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError

from .constants import KIND_TO_SCHEMA_FILE

_VALIDATOR_CODES = {
    "required": "schema_missing_field",
    "additionalProperties": "schema_unknown_field",
    "enum": "schema_invalid_enum",
    "const": "schema_invalid_const",
    "pattern": "schema_invalid_pattern",
    "format": "schema_invalid_format",
    "type": "schema_invalid_type",
    "minimum": "schema_below_minimum",
    "exclusiveMinimum": "schema_below_minimum",
    "maximum": "schema_above_maximum",
    "exclusiveMaximum": "schema_above_maximum",
    "minLength": "schema_too_short",
    "maxLength": "schema_too_long",
    "minItems": "schema_too_few_items",
    "maxItems": "schema_too_many_items",
    "uniqueItems": "schema_duplicate_items",
    "anyOf": "schema_no_valid_option",
    "oneOf": "schema_no_valid_option",
    "propertyNames": "schema_invalid_property",
}


@dataclass(frozen=True)
class SchemaViolation:
    """A flattened jsonschema error suitable for the CLI/API report."""

    code: str
    message: str
    path: str
    validator: str | None

    def to_dict(self) -> dict[str, str | None]:
        return {
            "code": self.code,
            "path": self.path,
            "message": self.message,
            "validator": self.validator,
        }


def schema_error_code(validator: str | None) -> str:
    if validator is None:
        return "schema_violation"
    return _VALIDATOR_CODES.get(validator, f"schema_{validator}")


def schema_path(error: ValidationError) -> str:
    parts = list(error.absolute_path)
    if not parts:
        return "$"
    path = "$"
    for part in parts:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            path += f".{part}"
    return path


def _jsonschema_error_key(error: ValidationError) -> tuple[str, str]:
    return (schema_path(error), error.message)


@cache
def load_schema(kind: str) -> dict[str, Any]:
    """Load a packaged schema by record kind."""

    schema_file = KIND_TO_SCHEMA_FILE.get(kind)
    if schema_file is None:
        raise ValueError(f"unknown catalogue kind: {kind!r}")
    resource = resources.files("inference_model_catalog").joinpath("schemas", schema_file)
    data = json.loads(resource.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"schema {schema_file} is not a JSON object")
    return data


@cache
def get_validator(kind: str) -> Draft202012Validator:
    """Return a cached Draft 2020-12 validator with format checking enabled."""

    schema = load_schema(kind)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def iter_schema_errors(kind: str, instance: Any) -> Iterator[SchemaViolation]:
    """Yield deterministic schema violations for one record."""

    errors = sorted(get_validator(kind).iter_errors(instance), key=_jsonschema_error_key)
    for error in errors:
        yield SchemaViolation(
            code=schema_error_code(error.validator),
            message=error.message,
            path=schema_path(error),
            validator=error.validator,
        )


def validate_instance(kind: str, instance: Any) -> list[SchemaViolation]:
    """Return all schema violations for an instance."""

    return list(iter_schema_errors(kind, instance))