# Changelog

All notable changes to this repository are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `model-catalog stats [--json]` for record counts, validation-status, runtime-engine,
  GPU-model, and quantization distributions, plus measured/estimated performance reference
  counts and recipe measured-performance coverage. The command validates the catalogue
  first and emits deterministic text or JSON output.

### Changed

- Extended tests for uncovered error paths: stale SQLite index schema versions, invalid
  `Content-Length` API requests, and schema violations whose paths include array indices.
- Clarified `model-catalog search --help` with the allowed runtime, quantization, and
  validation-status values and the exact matching semantics of text and context filters.

## [0.1.0] - 2026-11-28

### Added

- The read-only API defaults to port `8082` for consistency with the collection's
  gateway (`8080`), metering (`8081`), and security (`8443`) services.
- Python package `inference_model_catalog` and `model-catalog` CLI (Typer) at version
  0.1.0.
- JSON Schema Draft 2020-12 contracts for models, deployment recipes, and performance
  references, with unknown keys rejected and conditional evidence rules.
- Cross-file validation for duplicate ids, model/recipe/benchmark references, benchmark
  condition matching, parallelism bounds, context sizing warnings, and credential-like
  env values.
- YAML catalogue loader with single-document enforcement and duplicate-key rejection.
- SQLite index with `models`, `recipes`, `compatibility`, `performance`, and `meta`
  tables; atomic rebuild; read-only queries.
- In-memory and indexed search by model, GPU, GPU count, runtime, quantization, minimum
  context, and validation status.
- YAML/JSON `CatalogExport`.
- Read-only FastAPI API: health, readiness, model/recipe lists and details, search,
  request ids, JSON error envelopes, body limits, graceful shutdown.
- Offline demo and schema-valid untested recipe template generator.
- Seed catalogue with six real models, four recipes, one estimated placeholder reference
  with all metrics `null`, no measured values, and no `confirmed_tested` claims.
- Unit, integration (skipped by default), and documentation tests; CI matrix for Python
  3.11–3.13; Makefile; complete documentation; Apache-2.0 licence.

### Known limitations

- No GPU/hardware verification, measured performance, authentication, writable API, or
  pagination in 0.1.0.
- The wheel contains schemas but not the seed catalogue; supply `CATALOG_DIR`.
- Compatibility statuses are not guarantees and are not independently audited.