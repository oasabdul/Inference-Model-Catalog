"""Read-only FastAPI tests using Starlette's in-process TestClient."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from inference_model_catalog.api import create_app
from inference_model_catalog.constants import REQUEST_ID_RE
from inference_model_catalog.errors import CatalogValidationError


@pytest.fixture
def client(seed_catalog_path: Path) -> Iterator[TestClient]:
    app = create_app(seed_catalog_path)
    with TestClient(app) as test_client:
        yield test_client


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "inference-model-catalog",
        "version": "0.1.0",
    }
    assert response.headers["X-Request-ID"].startswith("req_")


def test_ready(client: TestClient) -> None:
    response = client.get("/ready")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["counts"] == {
        "models": 6,
        "recipes": 4,
        "performance_references": 1,
    }
    assert payload["index"] == "memory"


def test_root(client: TestClient) -> None:
    payload = client.get("/").json()
    assert payload["service"] == "inference-model-catalog"
    assert payload["read_only"] is True
    assert "/v1/search" in payload["endpoints"]


def test_list_models(client: TestClient) -> None:
    response = client.get("/v1/models")
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 6
    ids = [item["id"] for item in payload["items"]]
    assert "Qwen/Qwen2.5-7B-Instruct@main" in ids
    assert ids == sorted(ids)


def test_show_model_with_slash_in_id(client: TestClient) -> None:
    response = client.get("/v1/models/Qwen/Qwen2.5-7B-Instruct@main")
    assert response.status_code == 200
    payload = response.json()
    assert payload["model"]["id"] == "Qwen/Qwen2.5-7B-Instruct@main"
    assert payload["record"]["spec"]["parameter_count"] == 7610000000
    assert len(payload["recipes"]) == 1
    assert payload["recipes"][0]["recipe_id"] == "qwen2.5-7b-vllm-rtx-pro-6000"
    assert payload["recipes"][0]["validation"]["status"] == "expected_compatible"


def test_show_model_not_found(client: TestClient) -> None:
    response = client.get("/v1/models/Qwen/Does-Not-Exist@main")
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "model_not_found"
    assert error["type"] == "invalid_request_error"
    assert re.fullmatch(REQUEST_ID_RE, error["request_id"])


def test_list_recipes(client: TestClient) -> None:
    payload = client.get("/v1/recipes").json()
    assert payload["count"] == 4
    assert all("measured_performance" in item for item in payload["items"])


def test_show_recipe(client: TestClient) -> None:
    response = client.get("/v1/recipes/qwen2.5-7b-vllm-rtx-pro-6000")
    assert response.status_code == 200
    payload = response.json()
    assert payload["recipe"]["recipe_id"] == "qwen2.5-7b-vllm-rtx-pro-6000"
    assert payload["model"]["id"] == "Qwen/Qwen2.5-7B-Instruct@main"
    assert payload["recipe"]["measured_performance"] is False
    assert payload["recipe"]["estimated_performance"] is False
    assert payload["recipe"]["performance_reference_count"] == 1
    assert len(payload["performance_references"]) == 1
    assert payload["performance_references"][0]["spec"]["measurement_type"] == "estimated"


def test_show_recipe_not_found(client: TestClient) -> None:
    response = client.get("/v1/recipes/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "recipe_not_found"


def test_search_by_model(client: TestClient) -> None:
    payload = client.get("/v1/search", params={"model": "qwen"}).json()
    assert payload["count"] == 2
    assert all("Qwen" in item["model_id"] for item in payload["items"])


def test_search_combined_filters(client: TestClient) -> None:
    payload = client.get(
        "/v1/search",
        params={"gpu_count": 2, "status": "expected_compatible", "runtime": "sglang"},
    ).json()
    assert payload["count"] == 1
    assert payload["items"][0]["recipe_id"] == "qwen2.5-coder-7b-sglang-2x-rtx-4090"


def test_search_empty(client: TestClient) -> None:
    payload = client.get("/v1/search", params={"model": "nothing"}).json()
    assert payload == {"items": [], "count": 0}


def test_search_invalid_status_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/v1/search", params={"status": "probably"})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "invalid_request"
    assert re.fullmatch(REQUEST_ID_RE, error["request_id"])


def test_search_invalid_gpu_count_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/v1/search", params={"gpu_count": 0})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


def test_invalid_content_length_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/health", headers={"Content-Length": "not-a-number"})
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "invalid_content_length"
    assert error["message"] == "invalid Content-Length"
    assert re.fullmatch(REQUEST_ID_RE, error["request_id"])


def test_post_is_not_allowed(client: TestClient) -> None:
    response = client.post("/v1/models")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/v1/unknown")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_request_id_is_echoed_when_valid(client: TestClient) -> None:
    request_id = "req_" + "1" * 32
    response = client.get("/health", headers={"X-Request-ID": request_id})
    assert response.headers["X-Request-ID"] == request_id


def test_invalid_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "not-valid"})
    assert re.fullmatch(REQUEST_ID_RE, response.headers["X-Request-ID"])


def test_body_limit(seed_catalog_path: Path) -> None:
    app = create_app(seed_catalog_path, max_body_bytes=64)
    with TestClient(app) as client:
        response = client.post("/v1/search", content=b"x" * 100)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"


def test_api_with_sqlite_index(seed_catalog_path: Path, tmp_path: Path) -> None:
    database = tmp_path / "catalog.sqlite3"
    app = create_app(seed_catalog_path, database=database)
    with TestClient(app) as client:
        ready = client.get("/ready").json()
        search = client.get("/v1/search", params={"gpu": "4090"}).json()
    assert database.is_file()
    assert ready["index"] == "sqlite"
    assert search["count"] == 1


def test_invalid_catalogue_refuses_to_start(
    tmp_path: Path,
    write_catalog: Callable[..., Path],
    make_model: Callable[..., dict[str, Any]],
    make_recipe: Callable[..., dict[str, Any]],
) -> None:
    root = write_catalog(
        models=[make_model()],
        recipes=[make_recipe(model_id="missing/Model-1B@main")],
    )
    with pytest.raises(CatalogValidationError):
        create_app(root)