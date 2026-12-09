# Inference Model Catalog

An open, evidence-aware catalogue of GPU inference model deployment recipes. It ships
machine-readable JSON Schemas, a validated YAML catalogue, a SQLite search index, a
read-only HTTP API, and an offline demo. It does not download models and does not invent
compatibility or benchmark results.

Version **0.1.0**. Python **>=3.11**. Licence **Apache-2.0**.

## Overview

The catalogue answers a narrow question: *which deployment shapes are documented for a
real model, on which hardware, with which runtime, and what do we actually know about
them?* Every recipe carries an explicit validation status. A recipe that has not been
executed is `untested`; a recipe reasoned from published support is
`expected_compatible`; only evidence-backed hardware runs may be `confirmed_tested`.

The seed catalogue contains six real models, four schema-valid recipes, and one estimated
performance reference whose metric values are all `null`. The seed has **no**
`confirmed_tested` recipes and **no** measured performance values.

## Features

- JSON Schema Draft 2020-12 contracts for models, deployment recipes, and performance
  references, with unknown keys rejected.
- Cross-file validation: recipes must reference an existing model, benchmarks must
  reference an existing recipe and match its hardware/runtime conditions, duplicate ids
  are rejected, and measured performance references require a source and a numeric metric.
- YAML catalogue loading from `catalog/models`, `catalog/recipes`, and `catalog/benchmarks`.
- SQLite index with `models`, `recipes`, `compatibility`, and `performance` tables.
- Search by model text, GPU text, exact GPU count, runtime, quantization, minimum context,
  validation status, and combinations of those filters.
- Export of the complete catalogue as one YAML or JSON document.
- Catalogue statistics for record counts, validation-status, runtime-engine, GPU-model,
  and quantization distributions, plus measured/estimated performance reference and recipe
  coverage.
- Read-only FastAPI API with `/health`, `/ready`, `/v1/models`, `/v1/recipes`,
  `/v1/search`, JSON error envelopes, request ids, body limits, and graceful shutdown.
- Schema-valid recipe template generator that always emits `validation.status: untested`
  and no performance claims.
- Offline demo that validates, searches, indexes, templates, exports, and exercises the
  API in process.
- Tests cover positive/negative schema cases, cross-references, search/index equivalence,
  API contracts, CLI behavior, and the demo.

## Architecture

```text
catalog/*.yaml  ──►  loader.py  ──►  validation.py  ──►  validated in-memory Catalog
                         │                    │
                         │                    ├── JSON Schemas (Draft 2020-12)
                         │                    └── cross-file reference checks
                         ├──► search.py (scan YAML, no index required)
                         ├──► index.py ──► SQLite (models/recipes/compatibility/performance)
                         ├──► export.py ──► YAML or JSON
                         ├──► template.py ──► untested recipe template
                         └──► api.py ──► FastAPI read-only service
```

The YAML files are the source of truth. The SQLite index is a rebuildable optimization;
`list` and `search` work without it by scanning the catalogue. The API validates the
catalogue on startup and refuses to serve an invalid one. It mounts no write endpoints.

See [docs/architecture.md](docs/architecture.md) for details.

## Quick start

```bash
uv venv
uv pip install -e '.[dev]'
uv run model-catalog validate
uv run model-catalog demo
```

Build the index and search:

```bash
uv run model-catalog index --database /tmp/model-catalog.sqlite3
uv run model-catalog search --gpu "4090" --gpu-count 2 --json
uv run model-catalog show "Qwen/Qwen2.5-7B-Instruct@main"
```

Serve the read-only API:

```bash
uv run model-catalog serve --host 127.0.0.1 --port 8082
curl http://127.0.0.1:8082/health
curl "http://127.0.0.1:8082/v1/search?runtime=vllm&status=expected_compatible"
```

## Installation

From a checkout:

```bash
uv venv
uv pip install -e '.[dev]'
```

From a built wheel:

```bash
uv build
uv pip install dist/inference_model_catalog-0.1.0-py3-none-any.whl
```

A wheel contains the schemas but not the seed catalogue. Point `CATALOG_DIR` or
`--catalog` at a catalogue that contains `models/`, `recipes/`, `benchmarks/`, and
`schemas/`. The source checkout is the default catalogue for local use. See
[docs/installation.md](docs/installation.md).

## Configuration

CLI flags take precedence over environment variables, which take precedence over built-in
defaults. There is no service-level YAML app config; the catalogue itself is YAML.

| Variable | Default | Meaning |
|---|---|---|
| `CATALOG_DIR` | `./catalog`, then checkout `catalog/` | Catalogue directory |
| `CATALOG_DATABASE` | `<catalog>/.index/catalog.sqlite3` | SQLite index path; optional for `serve` |
| `CATALOG_HOST` | `127.0.0.1` | API bind address |
| `CATALOG_PORT` | `8082` | API bind port |
| `CATALOG_LOG_LEVEL` | `info` (fallback `PAI_LOG_LEVEL`) | `debug`, `info`, `warning`, `error` |
| `CATALOG_LOG_FORMAT` | `json` (fallback `PAI_LOG_FORMAT`) | `json` or `text` |
| `CATALOG_MAX_BODY_BYTES` | `1048576` | Reject request bodies larger than this |
| `CATALOG_TIMEOUT_KEEP_ALIVE_SECONDS` | `5` | Uvicorn keep-alive timeout |
| `CATALOG_GRACEFUL_SHUTDOWN_SECONDS` | `10` | Uvicorn graceful shutdown timeout |

Copy `.env.example` for safe placeholders. Do not commit real credentials; `.env` is
ignored. See [docs/configuration.md](docs/configuration.md).

## Usage

```text
model-catalog list [--json]
model-catalog search [--model TEXT] [--gpu TEXT] [--gpu-count N] [--runtime ENGINE]
                     [--quantization Q] [--context N] [--status STATUS] [--json]
model-catalog show MODEL_ID [--json]
model-catalog validate [PATH] [--json]
model-catalog stats [--json]
model-catalog export --format yaml|json --output FILE
model-catalog index [--database PATH]
model-catalog serve [--host HOST] [--port PORT] [--database PATH]
model-catalog new-recipe --model MODEL_ID [--output FILE]
model-catalog demo
model-catalog version
```

All data commands accept the global `--catalog PATH` option. Status values are
`confirmed_tested`, `expected_compatible`, `untested`, and `known_incompatible`. Runtime
engines are `vllm`, `sglang`, `triton`, `llama.cpp`, `tensorrt-llm`, and `dynamo`.

Examples:

```bash
uv run model-catalog search --model Qwen --context 32768 --json
uv run model-catalog search --gpu "RTX PRO" --status expected_compatible
uv run model-catalog stats --json
uv run model-catalog export --format json --output /tmp/catalog.json
uv run model-catalog new-recipe --model "Qwen/Qwen2.5-7B-Instruct@main" --output /tmp/recipe.yaml
```

See [docs/usage.md](docs/usage.md).

## HTTP API

The service is read-only and binds to loopback by default. There is no authentication in
0.1.0; deploy it behind the private inference gateway, a reverse proxy, or another
authentication layer if it must be reachable beyond localhost.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness: status, service, version |
| GET | `/ready` | Readiness, catalogue counts, index mode |
| GET | `/v1/models` | Model summaries |
| GET | `/v1/models/{model_id}` | Model record and its recipes |
| GET | `/v1/recipes` | Recipe summaries |
| GET | `/v1/recipes/{recipe_id}` | Recipe record and performance references |
| GET | `/v1/search` | Filtered recipe search |

Errors use the collection envelope:

```json
{
  "error": {
    "type": "invalid_request_error",
    "code": "model_not_found",
    "message": "model not found: Qwen/Unknown@main",
    "request_id": "req_0123456789abcdef0123456789abcdef"
  }
}
```

Model ids contain slashes; send the full path unescaped:

```bash
curl "http://127.0.0.1:8082/v1/models/Qwen/Qwen2.5-7B-Instruct@main"
```

See [docs/search-api.md](docs/search-api.md). Interactive docs are at `/docs`.

## Integration

`export` produces a single `CatalogExport` document that a runtime manager or deployment
kit can consume without reading the repository layout:

```bash
uv run model-catalog export --format json --output /tmp/catalog.json
```

Consumers should:

1. read `spec.models`, `spec.recipes`, and `spec.performance_references`;
2. check `spec.validation.status` before treating a recipe as compatible;
3. display `performance_reference_count`, `measured_performance`, and
   `estimated_performance` without upgrading their meaning;
4. never deploy a recipe solely because it appears in this catalogue.

The exported recipe keeps the canonical model id, runtime engine/version, hardware class,
container image, command, and validation status, matching the integration contract in the
collection's `INTEGRATION.md` (catalogue → runtime manager/deployment kit). See
[docs/architecture.md](docs/architecture.md) and [docs/search-api.md](docs/search-api.md).

## Testing

```bash
uv run pytest -q                                  # unit + skipped integration
uv run pytest -m "not integration and not gpu" -q # default CI selection
uv run ruff check .
uv run mypy src
uv run model-catalog validate
uv run model-catalog demo
```

Tests require no GPU, network, model download, external service, or database server.
Integration tests are marked `integration` and skipped unless `CATALOG_API_URL` points at
a running `serve` process. See [docs/testing.md](docs/testing.md).

## Data honesty

The catalogue's only compatibility vocabulary is the recipe `validation.status`:

- `confirmed_tested` — evidence exists for this exact recipe, hardware, and runtime.
- `expected_compatible` — reasoned from published support; not verified here.
- `untested` — not verified or evaluated.
- `known_incompatible` — documented failure.

The seed uses only `expected_compatible` and `untested`. Its one performance reference is
`estimated` with every metric `null` and explicit assumptions; it is a shape demonstration,
not a performance claim. There are no `measured` records in the seed. `null` is preferred
to invented numbers. See [docs/validation-status.md](docs/validation-status.md).

## Troubleshooting

- **“catalogue directory does not exist”** — pass `--catalog` or set `CATALOG_DIR`.
- **Validation says a recipe model is missing** — add the `Model` record or fix
  `metadata.model`; references are exact.
- **Search returns no results** — filters are ANDed, matching is case-insensitive, and
  `--context` is a minimum `max_model_len`, not an exact match.
- **`serve` fails to start** — the catalogue is invalid or the index path is not writable;
  omit `--database` to use in-memory search.
- **Port already in use** — choose `--port` or set `CATALOG_PORT`.

See [docs/troubleshooting.md](docs/troubleshooting.md) for operational errors and
[docs/faq.md](docs/faq.md) for questions about scope, compatibility status, and
contributing.

## Security

The service is read-only and has no authentication by default. Keep it on loopback or
behind the gateway/security layer. It does not accept writes, load models, execute recipe
commands, or contact upstream registries. Secrets must not appear in catalogue YAML;
literal credential-like environment values fail validation. See
[docs/security.md](docs/security.md) and [SECURITY.md](SECURITY.md).

## Contributing

Add YAML records, run validation, and open a pull request. `confirmed_tested` requires
reproducible evidence and maintainer review. `new-recipe` creates a schema-valid untested
template. See [CONTRIBUTING.md](CONTRIBUTING.md),
[docs/contributing-recipes.md](docs/contributing-recipes.md), and
[docs/roadmap.md](docs/roadmap.md) for current priorities.

## Licence

Apache License 2.0. See [LICENSE](LICENSE). Model licences are recorded per model; this
repository does not redistribute model weights. Catalogue metadata is provided without
warranty, including compatibility or performance fitness.