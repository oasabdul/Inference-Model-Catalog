# Troubleshooting

For conceptual questions about recipes, statuses, and contributing, see [faq.md](faq.md).

## Catalogue path problems

**`catalogue directory does not exist`**

Pass `--catalog /path/to/catalog` or set `CATALOG_DIR`. From the repository root the
default is `./catalog`; from another directory the tool cannot infer your checkout unless
the package's checkout catalog exists.

**`catalogue must contain a models/ directory`**

A catalogue root is the directory containing `models/`, `recipes/`, and `benchmarks/`, not
the model file's parent. Pass the root.

## Validation errors

**`recipe_model_not_found`**

`metadata.model` must exactly equal a `Model` id, including `@revision`. Check case and the
revision suffix.

**`benchmark_recipe_not_found`**

`spec.recipe_id` must exactly equal a recipe id.

**`benchmark_condition_mismatch`**

The performance reference disagrees with the recipe: runtime version, GPU model/count,
quantization, model revision, or context above the recipe maximum. Update the benchmark or
the recipe; do not loosen the schema to hide the mismatch.

**`performance_reference_not_found`**

A recipe lists a benchmark id that does not exist. Add the benchmark or remove the id.

**`parallelism_exceeds_gpu_count`**

Tensor × pipeline parallel size is larger than the declared GPU count.

**`plaintext_secret_in_recipe`**

A container env key looks like a credential and has a literal value. Use
`${HF_TOKEN}`-style placeholders.

**`max_model_len_exceeds_context` warning**

The recipe requests more context than the model's native maximum. This may be valid with
documented RoPE scaling; add a limitation explaining it, or lower the value.

**`kind_directory_mismatch`**

A record declares one kind but lives under the wrong directory. Move it to the matching
directory.

**`duplicate_id`**

Two files declare the same id. Duplicate ids are not allowed within a kind, even if paths
differ.

## YAML parse errors

- Each file must contain one YAML document.
- Duplicate mapping keys are rejected, not silently overwritten.
- Use spaces, not tabs.
- Quote version strings such as `"0.10.1"` when a YAML parser might coerce them.
- The top-level document must be a mapping.

## Search and index

**No results**

Filters are ANDed. `--context` is a minimum, not an exact match. `--model` is a substring
of model id/name/publisher; model ids use publisher casing such as `Qwen`, but matching is
case-insensitive.

**`catalogue index does not exist`**

Run `model-catalog index --database PATH`, or use the default path. `search` on the CLI
does not require the index.

**`index schema version is not ...; rebuild it`**

The package's index format changed or the file is from another version. Rebuild.

**Cannot write the index**

Use a writable destination or a temporary directory. `serve` can run without an index.

## API

**`serve` exits immediately**

The catalogue failed validation. Run `model-catalog validate` and fix errors. If you passed
a database, ensure its parent is writable or omit it for in-memory search.

**Port already in use**

Choose another port with `--port` or `CATALOG_PORT`.

**404 for a model id**

Use the full canonical id with publisher, slash, model, and `@revision`. The API route
accepts slashes in model ids.

**405 on POST/PUT/DELETE**

The API is intentionally read-only. Contributions go through Git.

**422 on search**

An enum value is invalid or a numeric filter is below 1. See
[search-api.md](search-api.md).

**413**

The request body exceeds `CATALOG_MAX_BODY_BYTES`. Catalogue queries are GETs and need no
body.

## Demo

`model-catalog demo` should work fully offline. If the API section is skipped, install the
dev extra (`httpx`) used by `fastapi.testclient`. The rest of the demo still runs. The demo
writes only to a temporary directory and does not build the repository index.

## Tests

**Integration tests skipped**

Expected. Set `CATALOG_API_URL` to a running service to run them, or run with
`pytest -m "not integration and not gpu"` to exclude them explicitly.

**PyYAML/mypy failures**

Install dev extras: `uv pip install -e '.[dev]'`. The `types-PyYAML` stubs are included.

**Starlette TestClient warning**

Some FastAPI/Starlette versions emit a deprecation warning about `httpx`. The tests filter
it; it does not affect the read-only service.