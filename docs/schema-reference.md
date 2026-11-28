# Schema reference

The three schemas use JSON Schema Draft 2020-12 and `additionalProperties: false` at the
record, metadata, and spec levels. Validation paths are reported as `$.spec.field` or
`$.spec.array[0]`.

Published copies: `catalog/schemas/`. Packaged copies used by the CLI:
`src/inference_model_catalog/schemas/`. A test asserts they are identical.

## Common envelope

| Field | Type | Rule |
|---|---|---|
| `apiVersion` | string | const `pai/v1` |
| `kind` | string | `Model`, `DeploymentRecipe`, or `PerformanceReference` |
| `metadata` | object | kind-specific, additional properties rejected |
| `spec` | object | kind-specific, additional properties rejected |

## `model.schema.json`

### metadata

| Field | Required | Rule |
|---|---|---|
| `id` | yes | `<publisher>/<model>@<revision>` pattern |
| `name` | yes | 1–200 chars |
| `publisher` | yes | 1–100 chars |
| `description` | no | 1–2000 chars |

### spec

| Field | Required | Rule |
|---|---|---|
| `source` | yes | URI, must start `http://` or `https://` |
| `revision` | yes | 1–200 chars, `[A-Za-z0-9._-]` |
| `architecture` | yes | `transformer`, `mixture-of-experts`, `state-space`, `hybrid` |
| `parameter_count` | yes | integer ≥ 1 |
| `expert_count` | yes | integer ≥ 1 or `null`; required integer for MoE |
| `context_length` | yes | integer ≥ 1 |
| `license` | yes | lowercase identifier matching `[a-z0-9][a-z0-9.+-]*` |
| `supported_quantizations` | yes | non-empty unique array of quantization enum |
| `required_runtime_features` | yes | unique array of `^[a-z][a-z0-9-]*$` strings |
| `notes` | yes | array of non-empty strings |

Quantization enum: `fp32`, `fp16`, `bf16`, `fp8`, `int8`, `int4`, `awq`, `gptq`, `gguf`.

## `recipe.schema.json`

### metadata

| Field | Required | Rule |
|---|---|---|
| `id` | yes | 3–64 char lowercase slug |
| `name` | yes | 1–200 chars |
| `model` | yes | canonical model id pattern |
| `description` | no | 1–2000 chars |

### spec.runtime

| Field | Required | Rule |
|---|---|---|
| `engine` | yes | `vllm`, `sglang`, `triton`, `llama.cpp`, `tensorrt-llm`, `dynamo` |
| `version` | yes | 1–64 chars, `[A-Za-z0-9._+-]` |

### spec.hardware

| Field | Required | Rule |
|---|---|---|
| `vendor` | yes | `nvidia`, `amd`, `intel`, `other` |
| `gpu_model` | yes | 1–200 chars |
| `gpu_count` | yes | integer 1–1024 |
| `gpu_memory_gb` | yes | number > 0, ≤ 2048 |

### spec.deployment

| Field | Required | Rule |
|---|---|---|
| `quantization` | yes | quantization enum |
| `tensor_parallel_size` | yes | integer 1–1024 |
| `pipeline_parallel_size` | yes | integer 1–1024 |
| `max_model_len` | yes | integer ≥ 1 |
| `gpu_memory_utilization` | yes | number > 0, ≤ 1 |
| `max_num_seqs` | yes | integer ≥ 1 |

Cross-file rule: TP × PP ≤ GPU count. A `max_model_len` above the model's native context
is a warning, not a schema error.

### spec.container

| Field | Required | Rule |
|---|---|---|
| `image` | yes | 1–500 chars |
| `env` | yes | object; keys uppercase `[A-Z_][A-Z0-9_]*`; string values |

Credential-like env keys with literal values fail cross-file validation.

### spec.command

Array of strings. The catalogue never executes it.

### spec.validation

| Field | Required | Rule |
|---|---|---|
| `status` | yes | `confirmed_tested`, `expected_compatible`, `untested`, `known_incompatible` |
| `evidence` | yes | string or `null`; string ≥ 10 chars when `confirmed_tested` |

### Other spec fields

| Field | Required | Rule |
|---|---|---|
| `limitations` | yes | array of non-empty strings |
| `performance_references` | yes | unique array of `bench_[0-9a-f]{32}` |

## `benchmark.schema.json`

### metadata

| Field | Required | Rule |
|---|---|---|
| `id` | yes | `bench_[0-9a-f]{32}` |
| `name` | no | 1–200 chars |

### spec

| Field | Required | Rule |
|---|---|---|
| `recipe_id` | yes | recipe id pattern |
| `measurement_type` | yes | `measured` or `estimated` |
| `conditions` | yes | object, fields below |
| `metrics` | yes | object, metric keys below |
| `assumptions` | for estimated | non-empty unique string array |
| `source` | yes | string or `null`; non-null string when measured |
| `notes` | yes | 1–4000 chars |

### conditions

All required: `model_revision`, `runtime_version`, `gpu_model`, `gpu_count`,
`quantization`, `context_length`, `concurrency`, `input_tokens`, `output_tokens`,
`workload_profile`.

Counts are integers; GPU count and concurrency ≥ 1; token counts ≥ 0; context length ≥ 1.
Cross-file validation rejects mismatches with the referenced recipe.

### metrics

All optional but only these keys are accepted. Each is number ≥ 0 or `null`:

- `output_tokens_per_second`
- `ttft_p50_seconds`
- `ttft_p95_seconds`
- `e2e_latency_p95_seconds`
- `requests_per_second`

A `measured` record must have at least one numeric metric. A measured record with all
`null` metrics fails. An `estimated` record may use `null` values when it explicitly says
no values are asserted.

## Validation error codes

CLI/API validation reports use stable codes, including:

- `schema_missing_field`, `schema_unknown_field`, `schema_invalid_enum`,
  `schema_invalid_pattern`, `schema_invalid_type`, `schema_below_minimum`,
  `schema_invalid_format`, `schema_no_valid_option`, `schema_duplicate_items`
- `yaml_parse_error`, `empty_document`, `missing_kind`, `unknown_kind`,
  `kind_directory_mismatch`, `duplicate_id`
- `recipe_model_not_found`, `benchmark_recipe_not_found`,
  `performance_reference_not_found`, `benchmark_condition_mismatch`,
  `parallelism_exceeds_gpu_count`, `plaintext_secret_in_recipe`
- warnings: `max_model_len_exceeds_context`, `benchmark_not_listed_by_recipe`,
  `measured_benchmark_on_unconfirmed_recipe`, `cross_file_checks_skipped`

## Validating changes

```bash
model-catalog validate
model-catalog validate path/to/record.yaml --json
```

Schema changes are contract changes. Update the packaged and published copies together,
bump the version according to SemVer, and update the CHANGELOG.