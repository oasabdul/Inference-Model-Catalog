# Usage

All commands use `uv run` in development; after installation the binary is
`model-catalog`. The global option `--catalog PATH` precedes the command:

```bash
model-catalog --catalog /srv/catalog validate
```

## `list`

Lists model records, including models with zero recipes.

```bash
model-catalog list
model-catalog list --json
```

JSON shape:

```json
{
  "items": [
    {
      "id": "Qwen/Qwen2.5-7B-Instruct@main",
      "name": "Qwen2.5 7B Instruct",
      "publisher": "Qwen",
      "architecture": "transformer",
      "parameter_count": 7610000000,
      "expert_count": null,
      "context_length": 32768,
      "license": "apache-2.0",
      "revision": "main",
      "recipe_count": 1
    }
  ],
  "count": 6
}
```

## `search`

Searches recipes, not models without recipes. Filters are ANDed.

```bash
model-catalog search --model Qwen
model-catalog search --gpu "RTX PRO" --status expected_compatible
model-catalog search --gpu-count 2 --runtime sglang --context 16384
model-catalog search --quantization bf16 --json
```

- `--model` matches model id, model name, or publisher, case-insensitively.
- `--gpu` matches the GPU model string, case-insensitively.
- `--gpu-count` is exact.
- `--runtime`, `--quantization`, `--status` accept the documented enum values and are
  case-insensitive on the CLI.
- `--context N` means `deployment.max_model_len >= N`.
- Results are sorted by model id and recipe id.
- `measured_performance` is true only for measured references with numeric values.
- `estimated_performance` is true only for estimated references with numeric values.

## `show`

```bash
model-catalog show "Qwen/Qwen2.5-7B-Instruct@main"
model-catalog show "Qwen/Qwen2.5-7B-Instruct@main" --json
```

The JSON shape contains `model` (summary), `record` (raw YAML record), and `recipes`
(search results). Model ids are exact and include `@revision`.

## `validate`

```bash
model-catalog validate
model-catalog validate catalog/
model-catalog validate catalog/models/Qwen/Qwen2.5-7B-Instruct.yaml
model-catalog validate --json
```

- A directory runs schema + duplicate + cross-file validation.
- A file inside a catalogue runs the full containing catalogue and sets `scope: file`.
- A standalone file runs schema validation only and warns
  `cross_file_checks_skipped`.

The JSON report contains `valid`, `scope`, `catalog`, `files_checked`, `counts`,
`compatibility`, `errors`, and `warnings`. Errors exit nonzero; warnings do not.

## `stats`

Summarizes the validated catalogue without a database or API:

```bash
model-catalog stats
model-catalog stats --json
```

Text output groups the counts and distributions:

```text
Catalogue: /srv/catalog
Models: 6  Recipes: 4  Performance references: 1

Validation status:
  confirmed_tested: 0
  expected_compatible: 2
  known_incompatible: 0
  untested: 2

Runtime engines:
  sglang: 1
  vllm: 3

GPU models:
  NVIDIA A100-SXM4-80GB: 1
  NVIDIA GeForce RTX 4090: 1
  NVIDIA L40S: 1
  NVIDIA RTX PRO 6000 Blackwell: 1

Quantization:
  bf16: 4

Performance references by measurement type:
  measured: 0
  estimated: 1

Recipes with measured performance: 0
Recipes without measured performance: 4
```

JSON output has the same data:

```json
{
  "catalog": "/srv/catalog",
  "counts": {
    "models": 6,
    "recipes": 4,
    "performance_references": 1
  },
  "validation_status": {
    "confirmed_tested": 0,
    "expected_compatible": 2,
    "known_incompatible": 0,
    "untested": 2
  },
  "runtime_engine": {
    "sglang": 1,
    "vllm": 3
  },
  "gpu_model": {
    "NVIDIA A100-SXM4-80GB": 1,
    "NVIDIA GeForce RTX 4090": 1,
    "NVIDIA L40S": 1,
    "NVIDIA RTX PRO 6000 Blackwell": 1
  },
  "quantization": {
    "bf16": 4
  },
  "performance_references": {
    "measured": 0,
    "estimated": 1
  },
  "recipes": {
    "with_measured_performance": 0,
    "without_measured_performance": 4
  }
}
```

- Validation statuses always include all four documented values, sorted by name.
- Runtime engines, GPU models, and quantizations include observed values only, sorted by
  name.
- Performance references are counted by `spec.measurement_type`.
- A recipe counts as having measured performance only when an attached measured reference
  has at least one numeric metric, matching `search` and `show`.
- The catalogue is validated first; an invalid catalogue exits `1` with the same error
  report as `validate`.

## `export`

```bash
model-catalog export --format yaml --output /tmp/catalog.yaml
model-catalog export --format json --output /tmp/catalog.json
model-catalog export --format json --output -
```

The full catalogue is sorted by id inside:

```yaml
apiVersion: pai/v1
kind: CatalogExport
metadata:
  name: inference-model-catalog
  version: 0.1.0
  exported_at: 2026-11-28T00:00:00Z
  counts: {...}
spec:
  models: []
  recipes: []
  performance_references: []
```

Export validates the catalogue first.

## `index`

```bash
model-catalog index
model-catalog index --database /var/lib/model-catalog/index.sqlite3
```

The command validates first and prints model, recipe, and performance-reference counts.
The index is a rebuildable optimization. Remove it safely at any time.

## `serve`

```bash
model-catalog serve
model-catalog serve --host 0.0.0.0 --port 8082
model-catalog serve --database /var/lib/model-catalog/index.sqlite3
```

Without `--database` (and without `CATALOG_DATABASE`), search uses the in-memory validated
catalogue. With a database, the index is rebuilt at startup and searches use SQLite.

The API is read-only. It binds to loopback by default. Use a gateway/reverse proxy for
authentication and TLS beyond localhost.

## `new-recipe`

```bash
model-catalog new-recipe --model "Qwen/Qwen2.5-7B-Instruct@main"
model-catalog new-recipe --model "Qwen/Qwen2.5-7B-Instruct@main" --output catalog/recipes/new.yaml
```

The template is schema-valid and deliberately incomplete:

- `spec.validation.status: untested`
- `spec.validation.evidence: null`
- `spec.performance_references: []`
- `runtime.version: TODO`, GPU model and container image contain TODO markers
- a limitation tells the contributor to verify on hardware and attach evidence

Replace TODOs, add evidence only when it exists, then validate before opening a PR. IDs are
made unique against the existing catalogue. Existing output files require `--force`.

## `demo`

```bash
model-catalog demo
```

Performs validation, status counts, two searches, a temporary SQLite build and query, a
template generation, an export, and an in-process API call. It uses no network, GPU, or
external database and writes only to a temporary directory.

## `version`

```bash
model-catalog version
# model-catalog 0.1.0
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success, or validation with warnings only |
| 1 | Catalogue invalid, record not found, I/O failure |
| 2 | CLI usage or configuration error |