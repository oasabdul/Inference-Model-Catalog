# Data model

The catalogue is YAML with a shared envelope:

```yaml
apiVersion: pai/v1
kind: <Model|DeploymentRecipe|PerformanceReference>
metadata:
  ...
spec:
  ...
```

Unknown keys are rejected at every level unless a schema explicitly defines them. The
schemas are Draft 2020-12 and live in `catalog/schemas/` and the installed package.

## Layout

```text
catalog/
  models/<publisher>/<model>.yaml
  recipes/<recipe-id>.yaml
  benchmarks/<benchmark-id>.yaml
  schemas/model.schema.json
  schemas/recipe.schema.json
  schemas/benchmark.schema.json
```

The loader scans recursively for `.yaml` and `.yml`. Directory placement must agree with
declared `kind`.

## Identifiers

- Model: `<publisher>/<model>@<revision>`, for example
  `Qwen/Qwen2.5-7B-Instruct@main`. Pattern:
  `^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*@[A-Za-z0-9][A-Za-z0-9._-]*$`
- Recipe: lowercase slug, 3–64 characters,
  `^[a-z0-9][a-z0-9._-]{1,62}[a-z0-9]$`.
- Performance reference: `bench_<32 lowercase hex>`.

Ids are unique within each kind across the whole catalogue directory.

## Model

```yaml
apiVersion: pai/v1
kind: Model
metadata:
  id: Qwen/Qwen2.5-7B-Instruct@main
  name: Qwen2.5 7B Instruct
  publisher: Qwen
spec:
  source: https://huggingface.co/Qwen/Qwen2.5-7B-Instruct
  revision: main
  architecture: transformer
  parameter_count: 7610000000
  expert_count: null
  context_length: 32768
  license: apache-2.0
  supported_quantizations: [bf16, fp16]
  required_runtime_features: [tensor-parallel, openai-api]
  notes:
    - Parameter count is rounded to the publisher's 7.6B class.
```

`source` is the upstream model page; the catalogue never downloads weights or runs model
code. `parameter_count` may be rounded but must be positive. `expert_count` is `null` for
dense models and required for `mixture-of-experts`. `supported_quantizations` is the set of
formats the catalogue is willing to consider for recipes, not a vendor guarantee.

## Deployment recipe

A recipe is a deployment shape for one model on one hardware class.

```yaml
apiVersion: pai/v1
kind: DeploymentRecipe
metadata:
  id: qwen2.5-7b-vllm-rtx-pro-6000
  name: Qwen2.5 7B Instruct on vLLM, 1x RTX PRO 6000 Blackwell
  model: Qwen/Qwen2.5-7B-Instruct@main
spec:
  runtime:
    engine: vllm
    version: "0.10.1"
  hardware:
    vendor: nvidia
    gpu_model: NVIDIA RTX PRO 6000 Blackwell
    gpu_count: 1
    gpu_memory_gb: 96
  deployment:
    quantization: bf16
    tensor_parallel_size: 1
    pipeline_parallel_size: 1
    max_model_len: 32768
    gpu_memory_utilization: 0.90
    max_num_seqs: 64
  container:
    image: vllm/vllm-openai:v0.10.1
    env: {}
  command:
    - "--model"
    - "Qwen/Qwen2.5-7B-Instruct"
  validation:
    status: expected_compatible
    evidence: null
  limitations:
    - Not executed by this catalogue.
  performance_references:
    - bench_5f2c9d8e7a614b3c9f0e1d2c3b4a5968
```

`hardware` + `validation` are the compatibility record for this recipe. There is one
hardware class per recipe; add another recipe for another GPU shape.

`container.env` holds non-secret values. Use `${VAR}` placeholders for credentials.
`command` is an argument list; the catalogue never executes it.

## Performance reference

```yaml
apiVersion: pai/v1
kind: PerformanceReference
metadata:
  id: bench_5f2c9d8e7a614b3c9f0e1d2c3b4a5968
  name: Qwen2.5 7B vLLM sizing placeholder (no metric values)
spec:
  recipe_id: qwen2.5-7b-vllm-rtx-pro-6000
  measurement_type: estimated
  conditions:
    model_revision: main
    runtime_version: "0.10.1"
    gpu_model: NVIDIA RTX PRO 6000 Blackwell
    gpu_count: 1
    quantization: bf16
    context_length: 32768
    concurrency: 16
    input_tokens: 512
    output_tokens: 256
    workload_profile: concurrent-chat
  metrics:
    output_tokens_per_second: null
    ttft_p50_seconds: null
    ttft_p95_seconds: null
    e2e_latency_p95_seconds: null
    requests_per_second: null
  assumptions:
    - No throughput, latency, or request-rate value is asserted by this record.
  source: null
  notes: Placeholder that demonstrates the record shape without inventing values.
```

`measured` records must have a non-null `source` and at least one numeric metric. `null`
is preferable to a fabricated number. `estimated` records must carry explicit
`assumptions`. See [validation-status.md](validation-status.md).

## Cross-file rules

- A recipe's `metadata.model` must resolve to a model.
- A performance reference's `spec.recipe_id` must resolve to a recipe.
- A recipe's `performance_references` must resolve to benchmarks.
- Benchmark conditions must match the recipe: model revision, runtime version, GPU model
  (case-insensitive), GPU count, quantization; benchmark context may be below the recipe
  maximum but not above it.
- Tensor × pipeline parallel size cannot exceed GPU count.
- Compatibility status is always explicit (`validation.status`), never inferred.

## Seed catalogue

Version 0.1.0 contains:

- 6 models: Qwen2.5 7B Instruct, Qwen2.5 Coder 7B Instruct, Llama 3.1 8B Instruct,
  Llama 3.3 70B Instruct, Mistral 7B Instruct v0.3, Gemma 2 9B IT;
- 4 recipes: 3 vLLM and 1 SGLang, across RTX PRO 6000, A100, L40S, and 2×RTX 4090;
- 1 estimated performance reference with all metric values `null`;
- 0 measured performance references;
- 0 `confirmed_tested` recipes; 2 `expected_compatible`, 2 `untested`.

No model weights are included.