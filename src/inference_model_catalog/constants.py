"""Shared constants and enumerations for the catalogue."""

from __future__ import annotations

from enum import StrEnum

SERVICE_NAME = "inference-model-catalog"
API_VERSION = "pai/v1"

MODEL_KIND = "Model"
RECIPE_KIND = "DeploymentRecipe"
BENCHMARK_KIND = "PerformanceReference"
KINDS = (MODEL_KIND, RECIPE_KIND, BENCHMARK_KIND)

KIND_TO_DIRECTORY = {
    MODEL_KIND: "models",
    RECIPE_KIND: "recipes",
    BENCHMARK_KIND: "benchmarks",
}
DIRECTORY_TO_KIND = {value: key for key, value in KIND_TO_DIRECTORY.items()}

KIND_TO_SCHEMA_FILE = {
    MODEL_KIND: "model.schema.json",
    RECIPE_KIND: "recipe.schema.json",
    BENCHMARK_KIND: "benchmark.schema.json",
}

MODEL_ID_RE = r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*@[A-Za-z0-9][A-Za-z0-9._-]*$"
RECIPE_ID_RE = r"^[a-z0-9][a-z0-9._-]{1,62}[a-z0-9]$"
BENCHMARK_ID_RE = r"^bench_[0-9a-f]{32}$"
REQUEST_ID_RE = r"^req_[0-9a-f]{32}$"

PERFORMANCE_METRIC_KEYS = (
    "output_tokens_per_second",
    "ttft_p50_seconds",
    "ttft_p95_seconds",
    "e2e_latency_p95_seconds",
    "requests_per_second",
)


class RuntimeEngine(StrEnum):
    VLLM = "vllm"
    SGLANG = "sglang"
    TRITON = "triton"
    LLAMA_CPP = "llama.cpp"
    TENSORRT_LLM = "tensorrt-llm"
    DYNAMO = "dynamo"


class Quantization(StrEnum):
    FP32 = "fp32"
    FP16 = "fp16"
    BF16 = "bf16"
    FP8 = "fp8"
    INT8 = "int8"
    INT4 = "int4"
    AWQ = "awq"
    GPTQ = "gptq"
    GGUF = "gguf"


class ValidationStatus(StrEnum):
    CONFIRMED_TESTED = "confirmed_tested"
    EXPECTED_COMPATIBLE = "expected_compatible"
    UNTESTED = "untested"
    KNOWN_INCOMPATIBLE = "known_incompatible"


class Architecture(StrEnum):
    TRANSFORMER = "transformer"
    MIXTURE_OF_EXPERTS = "mixture-of-experts"
    STATE_SPACE = "state-space"
    HYBRID = "hybrid"


class GpuVendor(StrEnum):
    NVIDIA = "nvidia"
    AMD = "amd"
    INTEL = "intel"
    OTHER = "other"


VALIDATION_STATUS_VALUES = tuple(status.value for status in ValidationStatus)
QUANTIZATION_VALUES = tuple(quantization.value for quantization in Quantization)
RUNTIME_ENGINE_VALUES = tuple(engine.value for engine in RuntimeEngine)
ARCHITECTURE_VALUES = tuple(architecture.value for architecture in Architecture)
GPU_VENDOR_VALUES = tuple(vendor.value for vendor in GpuVendor)

# Keys whose literal values look like committed credentials. Placeholders such as
# ${HF_TOKEN} are allowed; real values are rejected by cross-file validation.
SENSITIVE_ENV_KEY_RE = r"(?:^|_)(?:API_KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|PRIVATE_KEY)(?:$|_)"
ENV_PLACEHOLDER_RE = r"^\$\{[A-Za-z_][A-Za-z0-9_]*(?::-[^}]*)?\}$"