"""`model-catalog` command-line interface."""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any, NoReturn

import typer
from rich.console import Console
from rich.table import Table

from . import __version__
from .constants import (
    QUANTIZATION_VALUES,
    RUNTIME_ENGINE_VALUES,
    SERVICE_NAME,
    VALIDATION_STATUS_VALUES,
)
from .demo import run_demo
from .errors import (
    CatalogError,
    CatalogNotFoundError,
    CatalogValidationError,
    ConfigurationError,
)
from .export import build_export, dump_export
from .index import build_index
from .loader import Catalog, load_catalog
from .logging_config import configure_logging
from .report import ValidationReport
from .search import (
    SearchFilters,
    model_summary,
    result_for_recipe,
    search_catalog,
)
from .settings import Settings, database_from_environment
from .stats import CatalogStatistics, build_statistics
from .template import generate_recipe_template
from .validation import validate_catalog, validate_path

app = typer.Typer(
    name="model-catalog",
    help="Validated, evidence-aware catalogue of GPU inference deployment recipes.",
    no_args_is_help=True,
    add_completion=False,
)


def _console() -> Console:
    return Console(highlight=False, markup=False, width=120)


def _settings(ctx: typer.Context) -> Settings:
    settings = ctx.obj
    if not isinstance(settings, Settings):
        raise typer.Exit(2)
    return settings


def _echo_json(data: Any) -> None:
    typer.echo(json.dumps(data, indent=2, ensure_ascii=False))


def _fail(message: str, code: int = 1) -> NoReturn:
    typer.secho(f"error: {message}", err=True, fg=typer.colors.RED)
    raise typer.Exit(code)


def _print_issues(report: ValidationReport) -> None:
    if report.errors:
        typer.secho(f"Errors ({len(report.errors)}):", err=True, fg=typer.colors.RED)
        for issue in report.errors[:20]:
            typer.echo(f"  {issue.display()}", err=True)
        if len(report.errors) > 20:
            typer.echo(f"  ... {len(report.errors) - 20} more error(s)", err=True)
    if report.warnings:
        typer.secho(f"Warnings ({len(report.warnings)}):", err=True, fg=typer.colors.YELLOW)
        for issue in report.warnings[:20]:
            typer.echo(f"  {issue.display()}", err=True)
        if len(report.warnings) > 20:
            typer.echo(f"  ... {len(report.warnings) - 20} more warning(s)", err=True)


def _print_statistics(statistics: CatalogStatistics) -> None:
    console = _console()
    console.print(f"Catalogue: {statistics.catalog}")
    console.print(
        f"Models: {statistics.counts['models']}"
        f"  Recipes: {statistics.counts['recipes']}"
        f"  Performance references: {statistics.counts['performance_references']}"
    )
    sections = (
        ("Validation status", statistics.validation_status),
        ("Runtime engines", statistics.runtime_engine),
        ("GPU models", statistics.gpu_model),
        ("Quantization", statistics.quantization),
        (
            "Performance references by measurement type",
            statistics.performance_reference_measurement_type,
        ),
    )
    for title, values in sections:
        console.print("")
        console.print(f"{title}:")
        if not values:
            console.print("  (none)")
            continue
        for name, count in values.items():
            console.print(f"  {name}: {count}")
    console.print("")
    console.print(
        "Recipes with measured performance:"
        f" {statistics.recipes_with_measured_performance}"
    )
    console.print(
        "Recipes without measured performance:"
        f" {statistics.recipes_without_measured_performance}"
    )


def _require_catalog(settings: Settings) -> Catalog:
    try:
        catalog = load_catalog(settings.catalog_dir)
    except CatalogNotFoundError as exc:
        _fail(str(exc))
    report = validate_catalog(catalog)
    if not report.valid:
        typer.secho(
            f"error: catalogue validation failed with {report.error_count} error(s)",
            err=True,
            fg=typer.colors.RED,
        )
        _print_issues(report)
        raise typer.Exit(1)
    return catalog


def _choice(name: str, value: str | None, allowed: tuple[str, ...]) -> str | None:
    if value is None:
        return None
    normalized = value.strip().casefold()
    if normalized not in allowed:
        raise typer.BadParameter(
            f"must be one of: {', '.join(allowed)}", param_hint=name
        )
    return normalized


def _format_count(value: int) -> str:
    if value >= 1_000_000_000:
        return f"{value / 1_000_000_000:.1f}B"
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    return str(value)


@app.callback()
def callback(
    ctx: typer.Context,
    catalog: Path | None = typer.Option(
        None,
        "--catalog",
        envvar="CATALOG_DIR",
        help="Catalogue directory. Defaults to ./catalog or the installed checkout.",
        show_default=False,
    ),
) -> None:
    try:
        ctx.obj = Settings.from_cli(catalog)
    except ConfigurationError as exc:
        _fail(str(exc), code=2)


@app.command("list")
def list_command(
    ctx: typer.Context,
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
) -> None:
    """List models in the catalogue."""

    catalog = _require_catalog(_settings(ctx))
    items = [
        model_summary(catalog, record)
        for record in sorted(catalog.models, key=lambda item: item.record_id or "")
        if record.record_id is not None
    ]
    if json_output:
        _echo_json({"items": items, "count": len(items)})
        return

    table = Table(title=f"Models ({len(items)})")
    table.add_column("Model ID", overflow="fold")
    table.add_column("Name", overflow="fold")
    table.add_column("Parameters", justify="right")
    table.add_column("Context", justify="right")
    table.add_column("License")
    table.add_column("Recipes", justify="right")
    for item in items:
        table.add_row(
            item["id"],
            item["name"],
            _format_count(item["parameter_count"]),
            f"{item['context_length']:,}",
            item["license"],
            str(item["recipe_count"]),
        )
    _console().print(table)


@app.command("search")
def search_command(
    ctx: typer.Context,
    model: str | None = typer.Option(
        None,
        "--model",
        help="Case-insensitive substring of model id, model name, or publisher.",
    ),
    gpu: str | None = typer.Option(
        None, "--gpu", help="Case-insensitive substring of the GPU model."
    ),
    gpu_count: int | None = typer.Option(None, "--gpu-count", min=1, help="Exact GPU count."),
    runtime: str | None = typer.Option(
        None,
        "--runtime",
        help=f"Runtime engine: {', '.join(RUNTIME_ENGINE_VALUES)}.",
    ),
    quantization: str | None = typer.Option(
        None,
        "--quantization",
        help=f"Quantization: {', '.join(QUANTIZATION_VALUES)}.",
    ),
    context: int | None = typer.Option(
        None,
        "--context",
        min=1,
        help="Only recipes whose deployment.max_model_len is at least this value.",
    ),
    status: str | None = typer.Option(
        None,
        "--status",
        help=f"Validation status: {', '.join(VALIDATION_STATUS_VALUES)}.",
    ),
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
) -> None:
    """Search recipes by model, hardware, runtime, quantization, context, or status."""

    filters = SearchFilters(
        model=model,
        gpu=gpu,
        gpu_count=gpu_count,
        runtime=_choice("--runtime", runtime, RUNTIME_ENGINE_VALUES),
        quantization=_choice("--quantization", quantization, QUANTIZATION_VALUES),
        context=context,
        status=_choice("--status", status, VALIDATION_STATUS_VALUES),
    )
    catalog = _require_catalog(_settings(ctx))
    results = search_catalog(catalog, filters)
    if json_output:
        _echo_json(
            {
                "items": [result.to_dict() for result in results],
                "count": len(results),
                "filters": filters.as_dict(),
            }
        )
        return

    if not results:
        _console().print("No recipes matched.")
        return

    table = Table(title=f"Recipes ({len(results)})")
    table.add_column("Recipe", overflow="fold")
    table.add_column("Model", overflow="fold")
    table.add_column("Runtime")
    table.add_column("GPU", overflow="fold")
    table.add_column("GPUs", justify="right")
    table.add_column("Max ctx", justify="right")
    table.add_column("Status")
    table.add_column("Perf refs", justify="right")
    table.add_column("Measured")
    for result in results:
        table.add_row(
            result.recipe_id,
            result.model_id,
            f"{result.runtime_engine} {result.runtime_version}",
            result.gpu_model,
            f"{result.gpu_count}x",
            f"{result.max_model_len:,}",
            result.validation_status,
            str(result.performance_reference_count),
            "yes" if result.measured_performance else "no",
        )
    _console().print(table)


@app.command("show")
def show_command(
    ctx: typer.Context,
    model_id: str = typer.Argument(..., help="Canonical model id, including @revision."),
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
) -> None:
    """Show one model, its metadata, and its recipes."""

    catalog = _require_catalog(_settings(ctx))
    record = catalog.find_model(model_id)
    if record is None:
        _fail(f"model not found: {model_id}")
    summary = model_summary(catalog, record)
    recipes = [
        result_for_recipe(catalog, recipe) for recipe in catalog.recipes_for_model(model_id)
    ]
    if json_output:
        _echo_json(
            {
                "model": summary,
                "record": record.data,
                "recipes": [result.to_dict() for result in recipes],
            }
        )
        return

    console = _console()
    console.print(f"Model: {summary['id']}")
    console.print(f"Name: {summary['name']}")
    console.print(f"Publisher: {summary['publisher']}")
    console.print(
        f"Parameters: {_format_count(summary['parameter_count'])}"
        f"  Context: {summary['context_length']:,}"
        f"  License: {summary['license']}"
    )
    console.print(f"Architecture: {summary['architecture']}  Revision: {summary['revision']}")
    console.print(f"Recipes: {summary['recipe_count']}")
    if recipes:
        table = Table()
        table.add_column("Recipe", overflow="fold")
        table.add_column("Runtime")
        table.add_column("GPU", overflow="fold")
        table.add_column("Status")
        table.add_column("Measured")
        for recipe in recipes:
            table.add_row(
                recipe.recipe_id,
                f"{recipe.runtime_engine} {recipe.runtime_version}",
                recipe.gpu_model,
                recipe.validation_status,
                "yes" if recipe.measured_performance else "no",
            )
        console.print(table)


@app.command("validate")
def validate_command(
    ctx: typer.Context,
    path: Path | None = typer.Argument(
        None, help="Catalogue directory, file inside one, or standalone record."
    ),
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
) -> None:
    """Validate schemas, duplicate ids, and cross-file references."""

    settings = _settings(ctx)
    target = path if path is not None else settings.catalog_dir
    try:
        report = validate_path(target)
    except CatalogNotFoundError as exc:
        _fail(str(exc))

    if json_output:
        _echo_json(report.to_dict())
    else:
        if report.valid:
            typer.echo("Catalogue is valid.")
        else:
            typer.echo("Catalogue is invalid.")
        typer.echo(f"Scope: {report.scope}  Files checked: {report.files_checked}")
        typer.echo(
            f"Models: {report.counts.get('models', 0)}"
            f"  Recipes: {report.counts.get('recipes', 0)}"
            f"  Performance references: {report.counts.get('performance_references', 0)}"
        )
        if report.errors or report.warnings:
            _print_issues(report)
        else:
            typer.echo("Errors: 0  Warnings: 0")

    if not report.valid:
        raise typer.Exit(1)


@app.command("stats")
def stats_command(
    ctx: typer.Context,
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
) -> None:
    """Summarize catalogue counts and distributions."""

    catalog = _require_catalog(_settings(ctx))
    statistics = build_statistics(catalog)
    if json_output:
        _echo_json(statistics.to_dict())
        return
    _print_statistics(statistics)


@app.command("export")
def export_command(
    ctx: typer.Context,
    export_format: str = typer.Option(
        ..., "--format", help="Export format: yaml or json."
    ),
    output: Path = typer.Option(..., "--output", help="Output file, or - for stdout."),
) -> None:
    """Export the full catalogue as one YAML or JSON document."""

    normalized = export_format.strip().casefold()
    if normalized not in {"yaml", "json"}:
        raise typer.BadParameter("must be yaml or json", param_hint="--format")
    catalog = _require_catalog(_settings(ctx))

    text = dump_export(build_export(catalog), normalized)  # type: ignore[arg-type]
    if str(output) == "-":
        typer.echo(text, nl=False)
        return
    output = output.expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        output.write_text(text, encoding="utf-8")
    except OSError as exc:
        _fail(f"cannot write export: {exc}")
    typer.echo(f"Exported catalogue to {output}")


@app.command("index")
def index_command(
    ctx: typer.Context,
    database: Path | None = typer.Option(
        None,
        "--database",
        envvar="CATALOG_DATABASE",
        help="SQLite database path. Defaults to <catalog>/.index/catalog.sqlite3.",
        show_default=False,
    ),
) -> None:
    """Build the SQLite search index from YAML files."""

    settings = _settings(ctx)
    catalog = _require_catalog(settings)
    target = database if database is not None else settings.database
    try:
        stats = build_index(catalog, target)
    except (OSError, ValueError, sqlite3.Error) as exc:
        _fail(f"cannot build index: {exc}")
    typer.echo(
        f"Indexed {stats.models} models, {stats.recipes} recipes,"
        f" {stats.performance_references} performance references"
    )
    typer.echo(f"Database: {stats.path}")


@app.command("serve")
def serve_command(
    ctx: typer.Context,
    host: str | None = typer.Option(
        None, "--host", envvar="CATALOG_HOST", help="Bind address."
    ),
    port: int | None = typer.Option(
        None, "--port", envvar="CATALOG_PORT", min=1, max=65535, help="Bind port."
    ),
    database: Path | None = typer.Option(
        None,
        "--database",
        envvar="CATALOG_DATABASE",
        help="Optional SQLite index. Without it, search runs in memory.",
        show_default=False,
    ),
) -> None:
    """Serve the read-only FastAPI API with uvicorn."""

    import uvicorn

    from .api import create_app

    settings = _settings(ctx)
    catalog = _require_catalog(settings)
    bind_host = host or settings.host
    bind_port = port or settings.port
    selected_database = database if database is not None else database_from_environment(
        settings.catalog_dir
    )
    configure_logging(settings.log_level, settings.log_format)
    logger = logging.getLogger(__name__)
    try:
        api = create_app(catalog.root, selected_database, settings.max_body_bytes)
    except CatalogValidationError as exc:
        _print_issues(exc.report)
        _fail(str(exc))
    except (OSError, ValueError, sqlite3.Error) as exc:
        _fail(f"cannot start API: {exc}")
    logger.info("catalog_api_configured")
    logger.info("catalog_api_listening")
    typer.echo(
        f"Serving {SERVICE_NAME} {__version__} at http://{bind_host}:{bind_port}"
        f" (catalogue: {catalog.root})"
    )
    uvicorn.run(
        api,
        host=bind_host,
        port=bind_port,
        log_config=None,
        access_log=False,
        timeout_keep_alive=settings.timeout_keep_alive_seconds,
        timeout_graceful_shutdown=settings.graceful_shutdown_seconds,
    )


@app.command("new-recipe")
def new_recipe_command(
    ctx: typer.Context,
    model_id: str = typer.Option(..., "--model", help="Canonical model id."),
    output: Path | None = typer.Option(
        None, "--output", help="Write to this file; stdout when omitted."
    ),
    force: bool = typer.Option(False, "--force", help="Overwrite an existing output file."),
) -> None:
    """Generate a schema-valid, untested recipe template."""

    catalog = _require_catalog(_settings(ctx))
    try:
        template = generate_recipe_template(catalog, model_id)
    except CatalogError as exc:
        _fail(str(exc))
    if output is None:
        typer.echo(template.yaml_text, nl=False)
        return
    output = output.expanduser()
    if output.exists() and not force:
        _fail(f"output file already exists: {output} (use --force to overwrite)")
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        output.write_text(template.yaml_text, encoding="utf-8")
    except OSError as exc:
        _fail(f"cannot write recipe template: {exc}")
    typer.echo(f"Wrote recipe template to {output}")
    typer.echo("validation.status: untested; performance_references: []")


@app.command("demo")
def demo_command(ctx: typer.Context) -> None:
    """Run an offline demonstration: validate, search, index, template, export, API."""

    settings = _settings(ctx)
    try:
        run_demo(settings.catalog_dir, console=_console())
    except CatalogError as exc:
        _fail(str(exc))


@app.command("version")
def version_command() -> None:
    """Print the CLI version."""

    typer.echo(f"model-catalog {__version__}")


def main() -> None:
    """Console-script entry point."""

    app()


if __name__ == "__main__":
    main()