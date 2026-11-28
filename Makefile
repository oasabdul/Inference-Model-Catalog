SHELL := /bin/bash
.DEFAULT_GOAL := help

.PHONY: help install lint format typecheck test test-all validate demo build check clean distclean api

help:
	@echo "Targets:"
	@echo "  install     Create .venv and install the package with dev extras"
	@echo "  lint        Run ruff check"
	@echo "  format      Run ruff format"
	@echo "  typecheck   Run mypy on src"
	@echo "  test        Run unit tests (excludes integration and gpu markers)"
	@echo "  test-all    Run all collected tests (integration still skips unless enabled)"
	@echo "  validate    Validate the catalogue"
	@echo "  demo        Run the offline demo"
	@echo "  build       Build sdist and wheel"
	@echo "  check       lint + typecheck + test + validate + build"
	@echo "  clean       Remove build/test caches (keeps .venv)"
	@echo "  distclean   Remove build caches and .venv"
	@echo "  api         Serve the read-only API on localhost:8082"

install:
	uv venv
	uv pip install -e '.[dev]'

lint:
	uv run ruff check .

format:
	uv run ruff format .

typecheck:
	uv run mypy src

test:
	uv run pytest -m "not integration and not gpu" -q

test-all:
	uv run pytest -q

validate:
	uv run model-catalog validate

demo:
	uv run model-catalog demo

build:
	uv build

check: lint typecheck test validate build

clean:
	rm -rf build dist .pytest_cache .ruff_cache .mypy_cache .coverage htmlcov
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -type f -name '*.py[co]' -delete
	rm -f *.sqlite *.sqlite3

distclean: clean
	rm -rf .venv

api:
	uv run model-catalog serve --host 127.0.0.1 --port 8082