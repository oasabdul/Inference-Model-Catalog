# Development

## Setup

```bash
uv venv
uv pip install -e '.[dev]'
```

## Repository layout

```text
catalog/                     YAML source of truth + published schemas
src/inference_model_catalog/
  api.py                     FastAPI factory and response models
  cli.py                     Typer commands
  constants.py               enums, id patterns, vocabulary
  demo.py                    offline demo
  errors.py                  expected error types
  export.py                  CatalogExport YAML/JSON
  index.py                   SQLite builder and reader
  loader.py                  YAML loading, duplicate-key rejection
  logging_config.py          JSON Lines/text logging
  report.py                  Issue/ValidationReport
  schema.py                  JSON Schema loading/validation
  search.py                  filters, result shaping, in-memory search
  settings.py                CLI/env resolution
  template.py                schema-valid recipe template
  validation.py              schema + cross-file validation
  schemas/                   packaged schema copies
tests/unit/                  no network/GPU/external services
tests/integration/           marked, skipped by default
tests/gpu/                   GPU tests (none in 0.1.0)
docs/                        documentation
examples/                    schema-valid examples
```

## Commands

```bash
make install
make lint          # ruff check .
make typecheck     # mypy src
make test          # pytest -m "not integration and not gpu"
make validate      # model-catalog validate
make demo
make build         # uv build
make check
```

Direct equivalents:

```bash
uv run ruff check .
uv run mypy src
uv run pytest -q
uv run pytest -m "not integration and not gpu" -q
uv run model-catalog validate
uv run model-catalog demo
uv build
```

## Code style

- Python 3.11+, `from __future__ import annotations`.
- Ruff line length 100; imports sorted; modern typing (`X | None`).
- Keep validation deterministic: stable file paths, sorted records, sorted issues.
- Do not add network, model download, GPU, or service dependencies to unit tests.
- Prefer explicit error types from `errors.py` and the `Issue`/`ValidationReport` model.
- The YAML/JSON schema contract is authoritative; Pydantic models are API serialization
  models, not the source of validation truth.

## Changing schemas

1. Edit the packaged schema(s) under `src/inference_model_catalog/schemas/`.
2. Copy the identical file(s) to `catalog/schemas/`.
3. Update validation and tests, including negative cases.
4. Update `docs/schema-reference.md`.
5. Bump the version (SemVer) and CHANGELOG if the contract changes.
6. Run the full check.

A unit test compares packaged and published schema JSON; they must not drift.

The index schema version is `INDEX_SCHEMA_VERSION` in `index.py`. Increment it when table
or query semantics change so stale indexes are rejected with a rebuild instruction.

## Adding CLI or API behavior

- CLI flags are Typer options; keep the documented command signatures stable.
- JSON output must be clean (no Rich markup) and parseable.
- API changes must remain read-only and use the shared error envelope.
- Add positive and negative tests; no test may require an external service.
- Update README and docs.

## Versioning

- `VERSION`, `pyproject.toml`, and `src/inference_model_catalog/__init__.py` carry the same
  version. A test asserts consistency.
- Git tags use `vMAJOR.MINOR.PATCH`; 0.1.0 is the initial release.
- CHANGELOG follows Keep a Changelog.

## Commit and review

- One focused change per commit/PR.
- Do not commit `.venv`, `.env`, SQLite indexes, caches, or build artifacts.
- Describe tests run and validation results in the PR.
- `confirmed_tested` changes require evidence review; see CONTRIBUTING.

## No remote by default

This repository is prepared for a future remote but 0.1.0 does not create one. Do not push
or modify global Git config as part of routine development.