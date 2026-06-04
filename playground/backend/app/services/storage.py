"""Temporary file-storage lifecycle for uploaded PDFs.

Each extraction gets its own throwaway directory that is guaranteed to be
removed afterwards (context manager), so the service stays stateless and never
leaks disk.
"""

from __future__ import annotations

import contextlib
import shutil
import tempfile
from pathlib import Path
from typing import Iterator

from app.core.logging import get_logger
from app.domain.exceptions import InvalidPdfError

logger = get_logger(__name__)

_PDF_MAGIC = b"%PDF-"


def validate_pdf_bytes(data: bytes, filename: str) -> None:
    """Reject obviously non-PDF uploads before we ever spin up the JVM."""
    if not data:
        raise InvalidPdfError("Uploaded file is empty.")
    # The %PDF- marker is usually at offset 0 but the spec tolerates leading
    # bytes, so scan a small window.
    if _PDF_MAGIC not in data[:1024]:
        raise InvalidPdfError(
            f"'{filename}' does not look like a PDF (missing %PDF- header).",
        )


@contextlib.contextmanager
def workspace(filename: str, data: bytes) -> Iterator[tuple[Path, Path]]:
    """Yield ``(input_path, output_dir)`` inside a temp dir, cleaned on exit.

    Args:
        filename: Original upload name (used for the on-disk PDF name).
        data: Raw PDF bytes.

    Yields:
        A tuple of the written input PDF path and an empty output directory.
    """
    tmp_root = Path(tempfile.mkdtemp(prefix="odl_playground_"))
    try:
        # Normalise to a safe stem so output filenames are predictable.
        safe_stem = Path(filename).stem or "document"
        input_path = tmp_root / f"{safe_stem}.pdf"
        input_path.write_bytes(data)

        output_dir = tmp_root / "out"
        output_dir.mkdir()

        logger.info("Workspace ready: %s (%d bytes)", input_path.name, len(data))
        yield input_path, output_dir
    finally:
        with contextlib.suppress(Exception):
            shutil.rmtree(tmp_root, ignore_errors=True)
            logger.debug("Workspace cleaned: %s", tmp_root)
