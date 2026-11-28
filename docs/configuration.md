# Configuration

The catalogue has no service-level YAML application config. Its configuration surface is
the catalogue directory plus environment variables and CLI flags. Catalogue records are
YAML and are validated by JSON Schemas.

## Precedence

1. CLI flag (for example `--catalog`, `--database`, `--host`, `--port`)
2. Environment variable
3. Built-in default

There is no implicit `.env` loader: `uv run` and `model-catalog` do not read `.env`
automatically. Export the values in your shell, use a process manager, or use Compose's
`env_file`. `.env.example` documents safe placeholders only.

## Catalogue directory

`--catalog PATH` or `CATALOG_DIR` selects the directory. If neither is set, resolution is:

1. `$CATALOG_DIR`, if set;
2. `./catalog`, if it exists;
3. the `catalog/` directory in the checkout that contains the installed package, if it
   exists;
4. `./catalog` (which may not exist, producing a clear error).

A valid directory contains a `models/` directory. `recipes/` and `benchmarks/` may be
empty. `schemas/` is published for consumers but the CLI uses its packaged schemas.

Order of record loading is deterministic: all `*.yaml` and `*.yml` files under each
directory, sorted by path. Hidden paths are ignored. Each file must contain exactly one
YAML document with a mapping root.

## Index database

`--database PATH` or `CATALOG_DATABASE` selects the SQLite index. The `index` command
defaults to `<catalog>/.index/catalog.sqlite3`, creating parent directories as needed.

The index is rebuilt atomically: it is written to a temporary file in the destination
directory and moved into place. An existing index is replaced. SQLite files are ignored by
Git.

`serve` uses SQLite only when `--database` or `CATALOG_DATABASE` is provided. Without one,
the API searches the validated in-memory catalogue, and `/ready` reports
`"index": "memory"`.

## API settings

| Variable | CLI flag | Default | Constraint |
|---|---|---|---|
| `CATALOG_HOST` | `--host` | `127.0.0.1` | Bind address |
| `CATALOG_PORT` | `--port` | `8082` | 1–65535 |
| `CATALOG_MAX_BODY_BYTES` | — | `1048576` | Positive integer |
| `CATALOG_TIMEOUT_KEEP_ALIVE_SECONDS` | — | `5` | Positive integer |
| `CATALOG_GRACEFUL_SHUTDOWN_SECONDS` | — | `10` | Positive integer |

The API has no write routes, but it rejects an oversized body before routing and sets a
request-size guard for future middleware. Uvicorn applies keep-alive and graceful-shutdown
timeouts. Keep the bind address on loopback unless an authenticated proxy fronts it.

## Logging

| Variable | Default | Values |
|---|---|---|
| `CATALOG_LOG_LEVEL` | fallback `PAI_LOG_LEVEL`, then `info` | `debug`, `info`, `warning`, `error` |
| `CATALOG_LOG_FORMAT` | fallback `PAI_LOG_FORMAT`, then `json` | `json`, `text` |

`json` emits JSON Lines to stdout with `timestamp`, `level`, `service`, `version`, and
`message`. Contextual fields are added when present. `text` is for development. Never log
secrets; the application does not log request bodies, tokens, or catalogue env values.

## Recipe environment values

Recipe `spec.container.env` is for non-secret values. Credential-like keys such as
`HF_TOKEN`, `OPENAI_API_KEY`, or `AWS_SECRET_ACCESS_KEY` must use a placeholder:

```yaml
env:
  HF_TOKEN: ${HF_TOKEN}
  HF_HOME: /models/cache
```

The validator rejects literal values for credential-like keys. The placeholder is not
interpolated or persisted by the catalogue; the deployment system must supply it.

## JSON output

`list`, `search`, `show`, and `validate` accept `--json` for machine consumption. JSON is
written to stdout with two-space indentation and no logging noise. `export` writes one
`CatalogExport` document to a file or to stdout when `--output -` is used.

## Examples

```bash
CATALOG_DIR=/srv/catalog model-catalog validate
CATALOG_DATABASE=/var/lib/model-catalog/index.sqlite3 model-catalog index
CATALOG_HOST=127.0.0.1 CATALOG_PORT=8090 model-catalog serve
CATALOG_LOG_LEVEL=debug CATALOG_LOG_FORMAT=text model-catalog serve --port 8090
```