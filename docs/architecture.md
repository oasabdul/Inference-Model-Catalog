# Architecture

## Design goals

1. Keep the YAML catalogue as the source of truth.
2. Make validation authoritative and reproducible.
3. Never conflate an untested recipe with a tested one.
4. Make the common paths (list, search, validate, export) work without a database or API.
5. Keep the service read-only and safe to place behind a gateway.

## Components

```text
                    catalog/models/**/*.yaml
                    catalog/recipes/*.yaml
                    catalog/benchmarks/*.yaml
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│ loader.py                                                   │
│  • single-document YAML                                     │
│  • duplicate-key rejection                                  │
│  • kind ↔ directory agreement                               │
│  • CatalogRecord / Catalog in memory                        │
└──────────────────────────────┬──────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ schema.py         validation.py                            │
│  • Draft 2020-12  • per-record schema errors                │
│  • packaged JSON  • duplicate ids                           │
│  • format check   • cross-file references                   │
│                   • condition matching                      │
│                   • warnings (secrets, context, review)     │
└──────────────┬───────────────┬───────────────┬──────────────┘
               │               │               │
               ▼               ▼               ▼
          search.py        index.py         export.py
          in-memory        SQLite            YAML/JSON
          scan/filter      optimization      single document
               │               │
               └───────┬───────┘
                       ▼
                 api.py (FastAPI, read-only)
```

## Loader

The loader walks `models/`, `recipes/`, and `benchmarks/` recursively for `.yaml`/`.yml`
files. It ignores hidden paths. A custom `SafeLoader` rejects duplicate mapping keys that
PyYAML would otherwise silently collapse. Multiple documents in one file are rejected.

Records are kept as raw dictionaries so the JSON Schema remains authoritative. A record
stored under the wrong kind directory is still loaded by its declared kind, and validation
reports `kind_directory_mismatch`.

## Validation

Validation has two layers.

### Per-record schema

The packaged Draft 2020-12 schemas enforce:

- exact envelope values (`pai/v1`, kind);
- canonical id patterns;
- required fields and `additionalProperties: false`;
- enums for runtime engines, quantizations, architectures, vendors, and statuses;
- positive integer counts and bounded utilization;
- `confirmed_tested` requires evidence;
- `measured` requires a source and at least one numeric metric;
- `estimated` requires explicit assumptions.

The published copies live in `catalog/schemas/`; the CLI loads the identical packaged
copies under `src/inference_model_catalog/schemas/`. A test asserts they match.

### Cross-file validation

- Model, recipe, and benchmark ids are unique within their kind.
- Recipe `metadata.model` resolves to a model.
- Benchmark `spec.recipe_id` resolves to a recipe.
- Recipe `performance_references[]` resolve to benchmarks.
- Benchmark conditions match the recipe and model: revision, runtime version, GPU model
  (case-insensitive, whitespace-normalized), GPU count, quantization, and context (the
  benchmark context may be smaller than the recipe maximum but not larger).
- `tensor_parallel_size * pipeline_parallel_size` cannot exceed `gpu_count`.
- Literal credential-like container env values are rejected.
- Warnings cover a `max_model_len` above the model's native context, a benchmark not listed
  by its recipe, and a measured benchmark attached to a recipe not marked
  `confirmed_tested`.

`validate` exits nonzero only on errors. Warnings are reported but do not fail CI.

## Search

`search.py` filters a validated in-memory catalogue. Filters are ANDed:

- `model`: case-insensitive substring of model id, model name, or publisher;
- `gpu`: case-insensitive substring of the GPU model;
- `gpu_count`: exact count;
- `runtime`: exact normalized engine;
- `quantization`: exact normalized format;
- `context`: minimum recipe `max_model_len`;
- `status`: exact validation status.

Results are sorted by `(model_id, recipe_id)` and include model/runtime/hardware/status plus
`measured_performance`, `estimated_performance`, and `performance_reference_count`.
"Measured performance" is true only when a measured record has at least one numeric metric.

## Statistics

`stats.py` summarizes a validated catalogue without rebuilding indexes or querying the
API. It reuses `Catalog.counts` for record totals, `Catalog.compatibility_counts` for
validation statuses, and `search.result_for_recipe` for runtime/GPU/quantization
distributions and measured-performance coverage. Performance references are counted by
their `spec.measurement_type`. All distributions have deterministic key ordering.

## SQLite index

`index.py` rebuilds a versioned database atomically. Schema version 1 has:

| Table | Purpose |
|---|---|
| `meta` | index schema version, service version, build timestamp, counts |
| `models` | canonical model fields and revision |
| `recipes` | runtime, hardware, deployment, validation status |
| `compatibility` | one row per recipe's hardware/status/evidence/limitations |
| `performance` | measurement type, source, `has_values` |

Indexes cover model names, recipe model ids, runtime, GPU model, status, and performance
joins. Queries open the file read-only (`mode=ro`), so the API cannot mutate it through a
search. A missing or version-mismatched file raises a clear error.

## API

`create_app(catalog_dir, database=None)`:

1. loads and validates the catalogue;
2. refuses to start on errors;
3. optionally builds the SQLite index;
4. mounts read-only routes and error handlers.

The API searches through SQLite when an index was supplied, otherwise through the
in-memory catalogue. Both return the same result shape.

Request handling:

- `X-Request-ID` is accepted only when it matches `^req_[0-9a-f]{32}$`; otherwise a random
  `req_<32 hex>` is generated and echoed.
- Oversized or malformed `Content-Length` is rejected before routing.
- Errors use the collection JSON envelope with `type`, `code`, `message`, `request_id`.
- Unknown routes return 404; read-only route method violations return 405.
- No route writes catalogue data. FastAPI's interactive docs and OpenAPI schema are
  read-only GET endpoints.

Uvicorn owns SIGTERM/SIGINT handling. A FastAPI lifespan logs startup and shutdown, and
the CLI passes keep-alive and graceful-shutdown timeouts.

## Export and templates

`export.py` sorts records by id and wraps them in a `CatalogExport` envelope with version,
timestamp, and counts. It is a transport format, not a new source of truth.

`template.py` derives a recipe id from the model id, avoids collisions, and emits a
schema-valid template with `validation.status: untested`, `evidence: null`, empty
`performance_references`, TODO placeholders, and an explicit limitation. It never emits
`confirmed_tested` or performance values.

## Failure modes

- Invalid catalogue: query commands and the API exit/refuse before serving.
- Missing model/benchmark references: validation errors with file and JSON path.
- Missing or corrupt index: clear CLI/API error; rebuild with `index`.
- Read-only filesystem: use in-memory search by omitting `--database`.
- No GPU, network, or model download is ever required.