# Search and API

## Search semantics

The CLI and API share these filters and results.

| Filter | Type | Semantics |
|---|---|---|
| `model` | string | case-insensitive substring of model id, name, or publisher |
| `gpu` | string | case-insensitive substring of GPU model |
| `gpu_count` | integer ≥ 1 | exact GPU count |
| `runtime` | enum | exact engine |
| `quantization` | enum | exact format |
| `context` | integer ≥ 1 | minimum recipe `max_model_len` |
| `status` | enum | exact validation status |

All filters are ANDed. There is no pagination in 0.1.0; the catalogue is intentionally
small. Empty results are `200`/exit 0 with an empty list.

Result shape:

```json
{
  "recipe_id": "qwen2.5-7b-vllm-rtx-pro-6000",
  "recipe_name": "Qwen2.5 7B Instruct on vLLM, 1x RTX PRO 6000 Blackwell",
  "model_id": "Qwen/Qwen2.5-7B-Instruct@main",
  "model_name": "Qwen2.5 7B Instruct",
  "publisher": "Qwen",
  "runtime": {"engine": "vllm", "version": "0.10.1"},
  "hardware": {
    "vendor": "nvidia",
    "gpu_model": "NVIDIA RTX PRO 6000 Blackwell",
    "gpu_count": 1,
    "gpu_memory_gb": 96.0
  },
  "deployment": {
    "quantization": "bf16",
    "tensor_parallel_size": 1,
    "pipeline_parallel_size": 1,
    "max_model_len": 32768
  },
  "validation": {"status": "expected_compatible"},
  "measured_performance": false,
  "estimated_performance": false,
  "performance_reference_count": 1
}
```

`measured_performance` means a measured reference with at least one numeric metric exists.
`estimated_performance` means the same for an estimated reference. The booleans do not
imply quality and never upgrade a recipe's validation status.

## CLI examples

```bash
model-catalog search --model qwen
model-catalog search --gpu 4090 --gpu-count 2
model-catalog search --runtime vllm --context 32768
model-catalog search --status untested --json
```

The JSON response is `{ "items": [...], "count": N, "filters": {...} }`. The table view
displays recipe id, model, runtime, GPU, GPU count, context, status, performance-reference
count, and whether measured performance exists.

`list` and `search` scan YAML unless you build the index; the index is not consulted by the
CLI commands by default. `model-catalog index` builds it for other consumers and for
`serve`.

## API

Start:

```bash
model-catalog serve --host 127.0.0.1 --port 8080
# optionally: --database /var/lib/model-catalog/index.sqlite3
```

### `GET /health`

```json
{"status": "ok", "service": "inference-model-catalog", "version": "0.1.0"}
```

### `GET /ready`

```json
{
  "status": "ok",
  "service": "inference-model-catalog",
  "version": "0.1.0",
  "counts": {"models": 6, "recipes": 4, "performance_references": 1},
  "index": "memory"
}
```

`index` is `sqlite` when the process built/opened an index, otherwise `memory`. The service
loads and validates the catalogue before it starts, so a 200 means the in-memory state is
ready.

### `GET /v1/models`

```json
{"items": [{"id": "...", "recipe_count": 1, "...": "..."}], "count": 6}
```

### `GET /v1/models/{model_id}`

Model ids contain `/` and `@`; use the full path:

```bash
curl "http://127.0.0.1:8080/v1/models/Qwen/Qwen2.5-7B-Instruct@main"
```

Response contains `model` (summary), `record` (raw catalogue record), and `recipes`.

### `GET /v1/recipes`

Returns all recipe summaries. `GET /v1/recipes/{recipe_id}` adds the raw record, model
summary, and raw performance references.

```bash
curl "http://127.0.0.1:8080/v1/recipes/qwen2.5-7b-vllm-rtx-pro-6000"
```

### `GET /v1/search`

```bash
curl "http://127.0.0.1:8080/v1/search?model=qwen&runtime=vllm"
curl "http://127.0.0.1:8080/v1/search?gpu=4090&gpu_count=2&status=expected_compatible"
curl "http://127.0.0.1:8080/v1/search?context=32768"
```

Query parameters: `model`, `gpu`, `gpu_count`, `runtime`, `quantization`, `context`,
`status`. Enum values are exact and lowercase; invalid values return 422. `gpu_count` and
`context` must be ≥ 1.

### Root and docs

`GET /` reports service metadata and endpoints. `GET /docs` (Swagger UI) and
`GET /openapi.json` are read-only documentation endpoints.

## Error envelope

All API errors use:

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

Codes include `model_not_found`, `recipe_not_found`, `not_found`,
`method_not_allowed`, `invalid_request`, `request_too_large`,
`invalid_content_length`, and `internal_error`.

`X-Request-ID` is accepted only when it matches `^req_[0-9a-f]{32}$`; otherwise the server
generates one and returns it in the response header and error envelope.

A request with `Content-Length` above `CATALOG_MAX_BODY_BYTES` returns 413 before routing.
There are no write endpoints; `POST`/`PUT`/`DELETE` receive 405.

## Read-only and authentication

The API has no authentication and no writes. It binds to `127.0.0.1` by default. If it must
be reachable from other hosts, put it behind the private inference gateway, a reverse proxy
with authentication/TLS, or a network policy. See [security.md](security.md).

## Index-backed mode

`serve --database PATH` rebuilds the SQLite index before serving and uses the same filter
semantics as in-memory search. The index is versioned in its `meta` table; a stale or
corrupt file fails clearly instead of silently returning partial results. A test asserts
indexed and in-memory results are identical for a representative filter matrix.