"""Optional live API smoke tests. Skipped unless CATALOG_API_URL is set."""

from __future__ import annotations

import os

import httpx
import pytest

API_URL = os.getenv("CATALOG_API_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        API_URL is None,
        reason="set CATALOG_API_URL to an already-running model-catalog serve process",
    ),
]


def test_live_health() -> None:
    assert API_URL is not None
    response = httpx.get(f"{API_URL.rstrip('/')}/health", timeout=5.0)
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_live_search() -> None:
    assert API_URL is not None
    response = httpx.get(
        f"{API_URL.rstrip('/')}/v1/search",
        params={"gpu": "4090"},
        timeout=5.0,
    )
    assert response.status_code == 200
    assert response.json()["count"] >= 1