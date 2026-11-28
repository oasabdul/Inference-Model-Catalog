# Testing

## Principles

- Unit tests must not require a GPU, network access, model download, external service, or
  database server.
- Integration and GPU tests are marked and excluded/skipped by default.
- The demo is offline and deterministic in its counts and claims.
- Tests validate negative as well as positive cases; honesty rules are tested, not just
  documented.

## Commands

```bash
uv run pytest -q                                  # all collected; integration skipped
uv run pytest -m "not integration and not gpu" -q # default CI selection
uv run pytest -q tests/unit                       # unit only
uv run pytest -q tests/integration                # skipped unless enabled
uv run pytest -q --cov=inference_model_catalog    # if coverage tooling is installed
```

Pytest configuration is in `pyproject.toml`:

- `testpaths = ["tests"]`
- `addopts = "-ra"` shows skip reasons
- markers: `integration`, `gpu`
- a warning filter for a Starlette/httpx deprecation warning

The plain `uv run pytest -q` run collects the two integration tests and reports them as
skipped. The Makefile/CI selection deselects them entirely.

## Unit coverage

`tests/unit/` contains:

- **Schema** — valid model/recipe/benchmark records; missing fields; unknown keys; invalid
  ids, enums, patterns, counts, metrics; conditional `confirmed_tested` evidence;
  measured-without-source; measured-without-numeric-metric; estimated-without-assumptions;
  duplicate assumptions.
- **Validation** — duplicate ids; unknown model/recipe; unknown recipe performance
  reference; condition mismatches (runtime, GPU, count, quantization, context, revision);
  parallelism; context warnings; plaintext secrets; measured/unconfirmed warnings;
  file-inside-catalogue and standalone scopes; missing directories.
- **Search/index** — each filter, combined filters, case-insensitivity, empty results,
  performance booleans, SQLite table/count/version checks, memory/index equivalence,
  corrupt/missing index errors, atomic rebuild.
- **API** — health/ready, lists, model paths containing slash, recipe detail, 404/405/422
  envelopes, request ids, body limits, index mode, refusal to start on invalid catalogue.
- **CLI** — list/search/show/validate/stats/export/index/new-recipe/demo/version, JSON
  output, error exits, environment variable selection, missing catalogue.
- **Demo** — runs with `socket.create_connection` blocked; counts and summary.
- **Loader** — duplicate keys, multiple documents, invalid root, missing/unknown kind,
  directory mismatch, hidden files, `.yml`.
- **Export/template** — sorted envelope, YAML/JSON roundtrip, schema validity, untested
  template, unknown model, unique long ids.
- **Repository quality** — version consistency, schema copy synchronization, required
  docs/files, seed honesty (no confirmed/measured claims), examples.

## Integration tests

`tests/integration/` is marked `@pytest.mark.integration` and skipped unless
`CATALOG_API_URL` is set to an already-running service:

```bash
model-catalog serve --port 8090 &
CATALOG_API_URL=http://127.0.0.1:8090 uv run pytest -q tests/integration
```

They make HTTP requests and therefore are not part of the default offline suite. They do
not start a server or download anything.

## GPU tests

`tests/gpu/` is reserved for hardware execution tests. Version 0.1.0 has none. Any future
test must use `@pytest.mark.gpu`, document prerequisites, and be excluded by default.

## Determinism

- Counts and ordering are deterministic.
- API tests use the seed catalogue or temporary fixtures, never the network.
- Demo counts come from the seed; it writes only to a temporary directory.
- Export timestamps are not asserted exactly except when passed explicitly.
- Index builds use temporary directories in tests.

## What is not tested

- Actual GPU compatibility, model loading, inference, throughput, or latency. The seed
  contains no confirmed/measured claims; those require external hardware and evidence.
- Multi-user writes (there are none).
- Authentication (there is none in 0.1.0).
- High-load/performance behavior of uvicorn.