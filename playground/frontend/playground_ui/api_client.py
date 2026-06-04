"""Async HTTP client for the FastAPI extraction backend.

Runs server-side inside the Reflex backend (state event handlers), so the
browser never talks to FastAPI directly. The base URL comes from the
``PLAYGROUND_BACKEND_URL`` env var (set per-environment by docker-compose).
"""

from __future__ import annotations

import os
from typing import Any

import httpx

BACKEND_URL = os.getenv("PLAYGROUND_BACKEND_URL", "http://localhost:8000")

# Generous timeout: large PDFs can take a while in the JVM pipeline.
_TIMEOUT = httpx.Timeout(connect=10.0, read=600.0, write=60.0, pool=10.0)


async def check_health() -> bool:
    """Return True when the backend reports a usable engine."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{BACKEND_URL}/api/health")
            return resp.status_code == 200 and resp.json().get("status") == "healthy"
    except (httpx.HTTPError, ValueError):
        return False


async def extract(
    filename: str, data: bytes, config: dict[str, Any]
) -> tuple[bool, dict[str, Any]]:
    """POST a PDF + config to ``/api/extract``.

    Returns ``(ok, payload)`` where ``payload`` is the parsed
    ``ExtractionResponse`` on success, or an ``ErrorResponse``-shaped dict on
    failure (always carrying ``error_type`` / ``message``).
    """
    import json

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.post(
                f"{BACKEND_URL}/api/extract",
                files={"file": (filename, data, "application/pdf")},
                data={"config": json.dumps(config)},
            )
    except httpx.HTTPError as err:
        return False, {
            "error_type": "network_error",
            "message": "Could not reach the extraction backend.",
            "detail": str(err),
        }

    if resp.status_code == 200:
        return True, resp.json()

    # Try to surface the structured error the backend returned.
    try:
        body = resp.json()
        detail = body.get("detail", body)
        if isinstance(detail, dict) and "error_type" in detail:
            return False, detail
        return False, {
            "error_type": "backend_error",
            "message": f"Backend returned HTTP {resp.status_code}.",
            "detail": str(detail),
        }
    except ValueError:
        return False, {
            "error_type": "backend_error",
            "message": f"Backend returned HTTP {resp.status_code}.",
            "detail": resp.text[:500],
        }
