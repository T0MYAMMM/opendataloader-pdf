"""Health / liveness endpoint."""

from __future__ import annotations

import shutil
import subprocess

from fastapi import APIRouter

from app.core.logging import get_logger
from app.domain.models import HealthResponse

logger = get_logger(__name__)
router = APIRouter(tags=["health"])

_API_VERSION = "1.0.0"


def _java_available() -> bool:
    if shutil.which("java") is None:
        return False
    try:
        subprocess.run(
            ["java", "-version"],
            capture_output=True,
            check=True,
            timeout=10,
        )
        return True
    except (subprocess.SubprocessError, OSError):
        return False


def _library_importable() -> bool:
    try:
        import opendataloader_pdf  # noqa: F401

        return True
    except ImportError:
        return False


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report whether the engine's prerequisites are satisfied."""
    java_ok = _java_available()
    lib_ok = _library_importable()
    status = "healthy" if (java_ok and lib_ok) else "degraded"
    return HealthResponse(
        status=status,
        java_available=java_ok,
        library_importable=lib_ok,
        version=_API_VERSION,
    )
