"""Read-only FastAPI service for the model catalogue."""

from __future__ import annotations

import logging
import re
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__
from .constants import (
    REQUEST_ID_RE,
    SERVICE_NAME,
    Quantization,
    RuntimeEngine,
    ValidationStatus,
)
from .errors import CatalogValidationError
from .index import CatalogIndex, build_index
from .loader import Catalog, load_catalog
from .search import (
    RecipeResult,
    SearchFilters,
    model_summary,
    result_for_recipe,
    search_catalog,
)
from .validation import validate_catalog

logger = logging.getLogger(__name__)
_REQUEST_ID_PATTERN = re.compile(REQUEST_ID_RE)
_MAX_BODY_BYTES = 1_048_576


class APIModel(BaseModel):
    model_config = ConfigDict(protected_namespaces=())


class HealthResponse(APIModel):
    status: str
    service: str
    version: str


class ReadyResponse(APIModel):
    status: str
    service: str
    version: str
    counts: dict[str, int]
    index: str


class RootResponse(APIModel):
    service: str
    version: str
    read_only: bool
    endpoints: list[str]


class ModelSummary(APIModel):
    id: str
    name: str
    publisher: str
    architecture: str
    parameter_count: int
    expert_count: int | None
    context_length: int
    license: str
    revision: str
    recipe_count: int


class ModelListResponse(APIModel):
    items: list[ModelSummary]
    count: int


class RuntimeInfo(APIModel):
    engine: str
    version: str


class HardwareInfo(APIModel):
    vendor: str
    gpu_model: str
    gpu_count: int
    gpu_memory_gb: float


class DeploymentInfo(APIModel):
    quantization: str
    tensor_parallel_size: int
    pipeline_parallel_size: int
    max_model_len: int


class ValidationInfo(APIModel):
    status: str


class RecipeSummary(APIModel):
    recipe_id: str
    recipe_name: str
    model_id: str
    model_name: str
    publisher: str
    runtime: RuntimeInfo
    hardware: HardwareInfo
    deployment: DeploymentInfo
    validation: ValidationInfo
    measured_performance: bool
    estimated_performance: bool
    performance_reference_count: int


class RecipeListResponse(APIModel):
    items: list[RecipeSummary]
    count: int


class ModelDetailResponse(APIModel):
    model: ModelSummary
    record: dict[str, Any]
    recipes: list[RecipeSummary]


class RecipeDetailResponse(APIModel):
    recipe: RecipeSummary
    record: dict[str, Any]
    model: ModelSummary
    performance_references: list[dict[str, Any]]


class SearchResponse(APIModel):
    items: list[RecipeSummary]
    count: int


class _CatalogHTTPError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(message)


def _new_request_id() -> str:
    return f"req_{secrets.token_hex(16)}"


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", _new_request_id())


def _error_payload(
    request: Request,
    code: str,
    message: str,
    error_type: str = "invalid_request_error",
) -> dict[str, Any]:
    return {
        "error": {
            "type": error_type,
            "code": code,
            "message": message,
            "request_id": _request_id(request),
        }
    }


def _recipe_summary(result: RecipeResult) -> RecipeSummary:
    return RecipeSummary.model_validate(result.to_dict())


def _recipe_detail(catalog: Catalog, recipe_id: str) -> RecipeDetailResponse:
    record = catalog.find_recipe(recipe_id)
    if record is None:
        raise _CatalogHTTPError(404, "recipe_not_found", f"recipe not found: {recipe_id}")
    result = result_for_recipe(catalog, record)
    model_id = result.model_id
    model = catalog.find_model(model_id)
    assert model is not None
    benchmarks = catalog.benchmarks_for_recipe(recipe_id)
    return RecipeDetailResponse(
        recipe=_recipe_summary(result),
        record=record.data,
        model=ModelSummary.model_validate(model_summary(catalog, model)),
        performance_references=[benchmark.data for benchmark in benchmarks],
    )


def create_app(
    catalog_dir: Path,
    database: Path | None = None,
    max_body_bytes: int = _MAX_BODY_BYTES,
) -> FastAPI:
    """Create the read-only API. Catalogue validation happens before serving."""

    if max_body_bytes < 1:
        raise ValueError("max_body_bytes must be positive")

    catalog = load_catalog(catalog_dir)
    report = validate_catalog(catalog)
    if not report.valid:
        raise CatalogValidationError(report)

    index: CatalogIndex | None = None
    if database is not None:
        build_index(catalog, database)
        index = CatalogIndex(database)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        logger.info("catalog_api_starting")
        yield
        logger.info("catalog_api_stopped")

    app = FastAPI(
        title="Inference Model Catalog",
        description=(
            "Read-only catalogue of GPU inference deployment recipes. Validation status"
            " and performance references are presented exactly as recorded; untested"
            " recipes are not claims of compatibility."
        ),
        version=__version__,
        lifespan=lifespan,
    )
    app.state.catalog = catalog
    app.state.index = index
    app.state.max_body_bytes = max_body_bytes

    @app.middleware("http")
    async def request_context(request: Request, call_next: Any) -> Any:
        supplied = request.headers.get("x-request-id", "")
        request_id = supplied if _REQUEST_ID_PATTERN.fullmatch(supplied) else _new_request_id()
        request.state.request_id = request_id

        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                length = int(content_length)
            except ValueError:
                response = JSONResponse(
                    status_code=400,
                    content=_error_payload(request, "invalid_content_length", "invalid Content-Length"),
                )
                response.headers["X-Request-ID"] = request_id
                return response
            if length > max_body_bytes:
                response = JSONResponse(
                    status_code=413,
                    content=_error_payload(
                        request,
                        "request_too_large",
                        f"request body exceeds {max_body_bytes} bytes",
                    ),
                )
                response.headers["X-Request-ID"] = request_id
                return response

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(_CatalogHTTPError)
    async def catalog_http_error(request: Request, exc: _CatalogHTTPError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(request, exc.code, exc.message),
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_error(
        request: Request, _: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_error_payload(request, "invalid_request", "Invalid request parameters."),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code = {
            404: "not_found",
            405: "method_not_allowed",
        }.get(exc.status_code, f"http_{exc.status_code}")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        error_type = "server_error" if exc.status_code >= 500 else "invalid_request_error"
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(request, code, message, error_type),
        )

    @app.exception_handler(Exception)
    async def unhandled_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_api_error")
        return JSONResponse(
            status_code=500,
            content=_error_payload(
                request, "internal_error", "Internal server error.", "server_error"
            ),
        )

    @app.get("/", response_model=RootResponse)
    def root() -> RootResponse:
        return RootResponse(
            service=SERVICE_NAME,
            version=__version__,
            read_only=True,
            endpoints=[
                "/health",
                "/ready",
                "/v1/models",
                "/v1/models/{model_id}",
                "/v1/recipes",
                "/v1/recipes/{recipe_id}",
                "/v1/search",
                "/docs",
                "/openapi.json",
            ],
        )

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok", service=SERVICE_NAME, version=__version__)

    @app.get("/ready", response_model=ReadyResponse)
    def ready() -> ReadyResponse:
        return ReadyResponse(
            status="ok",
            service=SERVICE_NAME,
            version=__version__,
            counts=catalog.counts,
            index="sqlite" if index is not None else "memory",
        )

    @app.get("/v1/models", response_model=ModelListResponse)
    def list_models() -> ModelListResponse:
        items = [
            ModelSummary.model_validate(model_summary(catalog, record))
            for record in sorted(catalog.models, key=lambda item: item.record_id or "")
            if record.record_id is not None
        ]
        return ModelListResponse(items=items, count=len(items))

    @app.get("/v1/models/{model_id:path}", response_model=ModelDetailResponse)
    def show_model(model_id: str) -> ModelDetailResponse:
        record = catalog.find_model(model_id)
        if record is None:
            raise _CatalogHTTPError(404, "model_not_found", f"model not found: {model_id}")
        recipes = [
            _recipe_summary(result_for_recipe(catalog, recipe))
            for recipe in catalog.recipes_for_model(model_id)
        ]
        return ModelDetailResponse(
            model=ModelSummary.model_validate(model_summary(catalog, record)),
            record=record.data,
            recipes=recipes,
        )

    @app.get("/v1/recipes", response_model=RecipeListResponse)
    def list_recipes() -> RecipeListResponse:
        items = [
            _recipe_summary(result_for_recipe(catalog, record))
            for record in sorted(catalog.recipes, key=lambda item: item.record_id or "")
            if record.record_id is not None
        ]
        return RecipeListResponse(items=items, count=len(items))

    @app.get("/v1/recipes/{recipe_id}", response_model=RecipeDetailResponse)
    def show_recipe(recipe_id: str) -> RecipeDetailResponse:
        return _recipe_detail(catalog, recipe_id)

    @app.get("/v1/search", response_model=SearchResponse)
    def search(
        model: str | None = Query(None, description="Substring of model id or name"),
        gpu: str | None = Query(None, description="Substring of GPU model"),
        gpu_count: int | None = Query(None, ge=1, description="Exact GPU count"),
        runtime: RuntimeEngine | None = Query(None, description="Runtime engine"),
        quantization: Quantization | None = Query(None, description="Quantization format"),
        context: int | None = Query(None, ge=1, description="Minimum max_model_len"),
        status: ValidationStatus | None = Query(None, description="Validation status"),
    ) -> SearchResponse:
        filters = SearchFilters(
            model=model,
            gpu=gpu,
            gpu_count=gpu_count,
            runtime=runtime.value if runtime is not None else None,
            quantization=quantization.value if quantization is not None else None,
            context=context,
            status=status.value if status is not None else None,
        )
        results = index.search(filters) if index is not None else search_catalog(catalog, filters)
        items = [_recipe_summary(result) for result in results]
        return SearchResponse(items=items, count=len(items))

    return app


__all__ = ["APIModel", "create_app"]