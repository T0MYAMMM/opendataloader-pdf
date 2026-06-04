"""Adapter over the ``opendataloader-pdf`` engine.

This is the *only* module that imports the third-party library, so the rest of
the app depends on our domain types, not the engine. It maps an
``ExtractionConfig`` to ``convert(...)`` arguments, runs the (blocking) JVM
subprocess, reads the produced files back, and assembles an
``ExtractionResponse``.

The engine writes output files to a directory; we always request ``json`` so we
can compute metrics / element summaries / chunks even if the user only wanted
text or markdown.
"""

from __future__ import annotations

import json
import subprocess
import threading
from pathlib import Path
from typing import Any, Iterable

import opendataloader_pdf

from app.core.logging import get_logger
from app.domain.exceptions import EncryptedPdfError, ExtractionFailedError
from app.domain.models import (
    Chunk,
    DocumentMetadata,
    ExtractedImage,
    ExtractionConfig,
    ExtractionResponse,
    OutputKind,
    Outputs,
    PerformanceMetrics,
)
from app.services import chunking
from app.services.metrics import Timer
from app.services.storage import validate_pdf_bytes, workspace

logger = get_logger(__name__)

# Serialise the measured engine section so RUSAGE_CHILDREN memory readings stay
# attributable to a single extraction (see metrics.py).
_MEASURE_LOCK = threading.Lock()

# Substrings in engine output that indicate a password / encryption problem.
_ENCRYPTION_HINTS = ("password", "encrypted", "decrypt")


def _format_list(config: ExtractionConfig) -> list[str]:
    """Build the engine ``--format`` list, always including json."""
    kinds = {k.value for k in config.formats}
    kinds.add(OutputKind.json.value)
    return sorted(kinds)


def _convert_kwargs(config: ExtractionConfig, output_dir: Path) -> dict[str, Any]:
    """Translate our typed config into ``opendataloader_pdf.convert`` kwargs."""
    kwargs: dict[str, Any] = {
        "output_dir": str(output_dir),
        "format": _format_list(config),
        "reading_order": config.reading_order.value,
        "table_method": config.table_method.value,
        "image_output": config.image_output.value,
        "image_format": config.image_format.value,
        "use_struct_tree": config.use_struct_tree,
        "keep_line_breaks": config.keep_line_breaks,
        "include_header_footer": config.include_header_footer,
        "detect_strikethrough": config.detect_strikethrough,
        "sanitize": config.sanitize,
        "markdown_with_html": config.markdown_with_html,
        "quiet": True,
    }
    if config.pages:
        kwargs["pages"] = config.pages
    if config.password:
        kwargs["password"] = config.password
    if config.replace_invalid_chars:
        kwargs["replace_invalid_chars"] = config.replace_invalid_chars
    if config.content_safety_off:
        kwargs["content_safety_off"] = [f.value for f in config.content_safety_off]
    if config.threads and config.threads > 1:
        kwargs["threads"] = str(config.threads)
    if config.hybrid.value != "off":
        kwargs["hybrid"] = config.hybrid.value
        kwargs["hybrid_mode"] = config.hybrid_mode.value
        if config.hybrid_url:
            kwargs["hybrid_url"] = config.hybrid_url
    return kwargs


def _read_first(output_dir: Path, suffixes: Iterable[str]) -> str | None:
    """Return the text of the first output file matching any suffix."""
    for suffix in suffixes:
        matches = sorted(output_dir.rglob(f"*{suffix}"))
        if matches:
            return matches[0].read_text(encoding="utf-8", errors="replace")
    return None


def _count_elements(doc: dict[str, Any]) -> dict[str, int]:
    """Recursively tally element types across the document tree."""
    counts: dict[str, int] = {}

    def walk(node: dict[str, Any]) -> None:
        node_type = node.get("type")
        if isinstance(node_type, str):
            counts[node_type] = counts.get(node_type, 0) + 1
        for child in node.get("kids", []) or []:
            if isinstance(child, dict):
                walk(child)

    for top in doc.get("kids", []) or []:
        if isinstance(top, dict):
            walk(top)
    return counts


def _harvest_images(doc: dict[str, Any]) -> list[ExtractedImage]:
    """Collect embedded image elements (base64 data URIs) from the JSON tree."""
    images: list[ExtractedImage] = []

    def find_data_uri(node: dict[str, Any]) -> str | None:
        for value in node.values():
            if isinstance(value, str) and value.startswith("data:image"):
                return value
        return None

    def walk(node: dict[str, Any]) -> None:
        if node.get("type") == "image":
            uri = find_data_uri(node)
            if uri:
                images.append(
                    ExtractedImage(
                        page=node.get("page number"),
                        data_uri=uri,
                        bounding_box=node.get("bounding box"),
                    )
                )
        for child in node.get("kids", []) or []:
            if isinstance(child, dict):
                walk(child)

    for top in doc.get("kids", []) or []:
        if isinstance(top, dict):
            walk(top)
    return images


def _metadata(doc: dict[str, Any]) -> DocumentMetadata:
    return DocumentMetadata(
        file_name=doc.get("file name"),
        title=doc.get("title"),
        author=doc.get("author"),
        page_count=int(doc.get("number of pages") or 0),
        creation_date=doc.get("creation date"),
        modification_date=doc.get("modification date"),
    )


def _run_engine(input_path: Path, kwargs: dict[str, Any]) -> None:
    """Invoke the engine, mapping subprocess failures to domain errors."""
    try:
        opendataloader_pdf.convert(input_path=str(input_path), **kwargs)
    except subprocess.CalledProcessError as err:
        output = (err.output or "") + (getattr(err, "stderr", "") or "")
        lowered = output.lower()
        logger.warning("Engine returned non-zero exit %s", err.returncode)
        if any(hint in lowered for hint in _ENCRYPTION_HINTS):
            raise EncryptedPdfError(
                "This PDF appears to be encrypted. Provide the correct password.",
                detail=output[-800:] or None,
            ) from err
        raise ExtractionFailedError(
            "The PDF engine failed to process this document.",
            detail=output[-800:] or None,
        ) from err
    except FileNotFoundError as err:
        raise ExtractionFailedError(
            "Java runtime not found — the engine requires a JRE on PATH.",
            detail=str(err),
        ) from err


def process_pdf(filename: str, data: bytes, config: ExtractionConfig) -> ExtractionResponse:
    """Run a full extraction synchronously (call from a thread pool).

    Raises:
        InvalidPdfError, EncryptedPdfError, ExtractionFailedError on failure.
    """
    logger.info("Starting extraction for '%s' (formats=%s)", filename, _format_list(config))
    validate_pdf_bytes(data, filename)

    with workspace(filename, data) as (input_path, output_dir):
        with _MEASURE_LOCK:
            timer = Timer()
            with timer:
                _run_engine(input_path, _convert_kwargs(config, output_dir))
        measurement = timer.result
        assert measurement is not None  # set by the Timer context manager

        # --- Read the JSON output (always requested) for structure/metrics. ---
        json_text = _read_first(output_dir, [".json"])
        if json_text is None:
            raise ExtractionFailedError(
                "The engine produced no JSON output for this document."
            )
        doc: dict[str, Any] = json.loads(json_text)
        logger.info("Engine produced %d pages", doc.get("number of pages", 0))

        # --- Optional text outputs. ---
        wanted = {k.value for k in config.formats}
        outputs = Outputs(json_doc=doc)
        if OutputKind.text.value in wanted:
            outputs.text = _read_first(output_dir, [".txt", ".text"])
        if OutputKind.markdown.value in wanted:
            outputs.markdown = _read_first(output_dir, [".md", ".markdown"])
        if OutputKind.html.value in wanted:
            outputs.html = _read_first(output_dir, [".html", ".htm"])

        # --- Derived artefacts. ---
        element_summary = _count_elements(doc)
        images = _harvest_images(doc)
        chunks: list[Chunk] = chunking.build_chunks(doc, filename, config.chunking)

        page_count = int(doc.get("number of pages") or 0) or 1
        element_count = sum(element_summary.values())
        metrics = PerformanceMetrics(
            processing_time_ms=measurement.elapsed_ms,
            time_per_page_ms=round(measurement.elapsed_ms / page_count, 1),
            peak_child_memory_mb=measurement.peak_child_memory_mb,
            output_size_bytes=len(json_text.encode("utf-8")),
            element_count=element_count,
            page_count=int(doc.get("number of pages") or 0),
        )

        warnings: list[str] = []
        if config.hybrid.value != "off" and config.hybrid_mode.value != "full":
            warnings.append(
                "Hybrid enrichments only run in --hybrid-mode full; "
                "auto mode may skip backend enrichment."
            )

        logger.info(
            "Extraction complete: %s in %.1f ms (%d elements)",
            filename,
            measurement.elapsed_ms,
            element_count,
        )
        return ExtractionResponse(
            filename=filename,
            metadata=_metadata(doc),
            outputs=outputs,
            element_summary=element_summary,
            chunks=chunks,
            images=images,
            metrics=metrics,
            warnings=warnings,
        )
