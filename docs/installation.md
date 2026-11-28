# Installation

## Requirements

- Python 3.11 or newer (CI covers 3.11, 3.12, 3.13).
- `uv` for the supported development environment. pip works for installing a wheel.
- No GPU, CUDA driver, model download, database server, or network service is required.

## Development checkout

```bash
cd inference-model-catalog
uv venv
uv pip install -e '.[dev]'
```

`uv venv` creates `.venv` using an available Python. If several interpreters are
installed, select one explicitly:

```bash
uv venv --python 3.11
uv pip install -e '.[dev]'
```

Verify the installation and the catalogue:

```bash
uv run model-catalog version
uv run model-catalog validate
uv run model-catalog demo
```

`uv run model-catalog validate` uses the checkout's `catalog/` directory when run from the
repository. From another working directory, pass `--catalog` or set `CATALOG_DIR`.

`uv.lock` is committed for reference; the supported setup command remains
`uv pip install -e '.[dev]'` as documented above.

## Runtime-only installation

```bash
uv pip install .
```

The runtime dependency set includes Typer, Pydantic, PyYAML, jsonschema, FastAPI, uvicorn,
and Rich. Development adds pytest, ruff, mypy, httpx, and PyYAML type stubs.

## Wheel installation

```bash
uv build
uv pip install dist/inference_model_catalog-0.1.0-py3-none-any.whl
```

The wheel includes the three JSON Schemas and the `py.typed` marker, but not the seed
catalogue. Supply a catalogue directory containing:

```text
models/
recipes/
benchmarks/
schemas/
```

Then run:

```bash
export CATALOG_DIR=/srv/inference-model-catalog/catalog
model-catalog validate
model-catalog list
```

`catalog/schemas/` mirrors the packaged schemas for consumers. The CLI validates against
its packaged schemas. If a future release changes the schema contract, use the matching
package version.

## Make targets

```bash
make install     # uv venv + uv pip install -e '.[dev]'
make test        # pytest -m "not integration and not gpu"
make lint        # ruff check .
make typecheck   # mypy src
make validate    # model-catalog validate
make demo        # model-catalog demo
make check       # lint + typecheck + test + validate + build
```

## Next steps

- [Configuration](configuration.md)
- [Usage](usage.md)
- [Data model](data-model.md)