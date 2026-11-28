"""Schema-valid deployment recipe template generation."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import yaml

from .constants import API_VERSION, RECIPE_KIND
from .errors import RecordNotFoundError, TemplateError
from .loader import Catalog
from .schema import validate_instance


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9._-]+", "-", value.lower()).strip("-")
    return slug or "model"


def _recipe_id_base(model_id: str) -> str:
    match = re.fullmatch(
        r"(?P<publisher>[A-Za-z0-9][A-Za-z0-9._-]*)/"
        r"(?P<model>[A-Za-z0-9][A-Za-z0-9._-]*)@(?P<revision>[A-Za-z0-9][A-Za-z0-9._-]*)",
        model_id,
    )
    if match is None:
        raise TemplateError(f"invalid model id: {model_id!r}")
    base = f"{_slug(match.group('publisher'))}-{_slug(match.group('model'))}-vllm-single-gpu"
    return base[:60].rstrip("-")


def unique_recipe_id(base: str, existing_ids: set[str]) -> str:
    """Return a recipe id not present in existing_ids, respecting the 64-char limit."""

    if base not in existing_ids:
        return base
    index = 2
    while True:
        suffix = f"-{index}"
        candidate = f"{base[: 63 - len(suffix)].rstrip('-')}{suffix}"
        if candidate not in existing_ids:
            return candidate
        index += 1


@dataclass(frozen=True)
class RecipeTemplate:
    recipe: dict[str, Any]
    yaml_text: str

    @property
    def recipe_id(self) -> str:
        return str(self.recipe["metadata"]["id"])


def generate_recipe_template(catalog: Catalog, model_id: str) -> RecipeTemplate:
    """Generate a schema-valid vLLM single-GPU recipe with untested status."""

    model = catalog.find_model(model_id)
    if model is None:
        raise RecordNotFoundError(f"model not found: {model_id}")

    model_name = model.name or model_id
    context_length = model.data.get("spec", {}).get("context_length", 8192)
    if not isinstance(context_length, int) or context_length < 1:
        context_length = 8192
    max_model_len = min(context_length, 32768)

    existing_ids = {
        record.record_id for record in catalog.recipes if record.record_id is not None
    }
    recipe_id = unique_recipe_id(_recipe_id_base(model_id), existing_ids)

    recipe: dict[str, Any] = {
        "apiVersion": API_VERSION,
        "kind": RECIPE_KIND,
        "metadata": {
            "id": recipe_id,
            "name": f"{model_name} on vLLM, single GPU (template)",
            "model": model_id,
        },
        "spec": {
            "runtime": {"engine": "vllm", "version": "TODO"},
            "hardware": {
                "vendor": "nvidia",
                "gpu_model": "TODO GPU MODEL",
                "gpu_count": 1,
                "gpu_memory_gb": 24,
            },
            "deployment": {
                "quantization": "bf16",
                "tensor_parallel_size": 1,
                "pipeline_parallel_size": 1,
                "max_model_len": max_model_len,
                "gpu_memory_utilization": 0.9,
                "max_num_seqs": 64,
            },
            "container": {
                "image": "TODO CONTAINER IMAGE",
                "env": {},
            },
            "command": [],
            "validation": {"status": "untested", "evidence": None},
            "limitations": [
                "Generated template: replace every TODO, verify on real hardware,"
                " and attach reproducible evidence before claiming compatibility."
            ],
            "performance_references": [],
        },
    }

    violations = validate_instance(RECIPE_KIND, recipe)
    if violations:
        details = "; ".join(f"{item.path}: {item.message}" for item in violations)
        raise TemplateError(f"generated recipe is not schema-valid: {details}")

    yaml_text = yaml.safe_dump(
        recipe,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
        width=100,
    )
    return RecipeTemplate(recipe=recipe, yaml_text=yaml_text)