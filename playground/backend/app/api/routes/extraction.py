"""Extraction endpoints: option discovery + the main extract route."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.core.logging import get_logger
from app.domain.exceptions import FileTooLargeError, PlaygroundError, ProcessingTimeoutError
from app.domain.models import (
    ChunkStrategy,
    ContentSafetyFilter,
    ErrorResponse,
    ExtractionConfig,
    ExtractionResponse,
    HybridBackend,
    ImageFormat,
    ImageOutput,
    OutputKind,
    ReadingOrder,
    TableMethod,
)
from app.services import pdf_processor

logger = get_logger(__name__)
router = APIRouter(tags=["extraction"])


@router.get("/config/options")
def config_options() -> dict[str, Any]:
    """Expose enum choices + defaults so the UI builds its sidebar from one source."""
    return {
        "formats": [e.value for e in OutputKind],
        "reading_order": [e.value for e in ReadingOrder],
        "table_method": [e.value for e in TableMethod],
        "image_output": [e.value for e in ImageOutput],
        "image_format": [e.value for e in ImageFormat],
        "content_safety_off": [e.value for e in ContentSafetyFilter],
        "hybrid": [e.value for e in HybridBackend],
        "chunk_strategy": [e.value for e in ChunkStrategy],
        "defaults": ExtractionConfig().model_dump(mode="json"),
    }


@router.post(
    "/extract",
    response_model=ExtractionResponse,
    responses={
        413: {"model": ErrorResponse},
        415: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
)
async def extract(
    file: UploadFile = File(..., description="The PDF to process."),
    config: str = Form("{}", description="JSON-encoded ExtractionConfig."),
    settings: Settings = Depends(get_settings),
) -> ExtractionResponse:
    """Run an extraction. Blocking JVM work is offloaded to a thread pool."""
    # --- Parse & validate the config payload. ---
    try:
        raw = json.loads(config) if config.strip() else {}
        parsed_config = ExtractionConfig.model_validate(raw)
    except (json.JSONDecodeError, ValidationError) as err:
        raise HTTPException(
            status_code=422,
            detail=ErrorResponse(
                error_type="invalid_config",
                message="The extraction configuration is invalid.",
                detail=str(err),
            ).model_dump(),
        ) from err

    # --- Read upload with a hard size cap. ---
    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        err = FileTooLargeError(
            f"File exceeds the {settings.max_upload_bytes // (1024 * 1024)} MB limit."
        )
        raise HTTPException(status_code=err.status_code, detail=_to_error(err))

    filename = file.filename or "document.pdf"
    logger.info("POST /extract: %s (%d bytes)", filename, len(data))

    # --- Run the engine off the event loop, with a timeout. ---
    try:
        coro = run_in_threadpool(pdf_processor.process_pdf, filename, data, parsed_config)
        if settings.extraction_timeout:
            return await asyncio.wait_for(coro, timeout=settings.extraction_timeout)
        return await coro
    except asyncio.TimeoutError as err:
        timeout_err = ProcessingTimeoutError(
            "Processing timed out. The PDF may be very large or complex."
        )
        raise HTTPException(
            status_code=timeout_err.status_code, detail=_to_error(timeout_err)
        ) from err
    except PlaygroundError as err:
        logger.warning("Extraction failed (%s): %s", err.error_type, err.message)
        raise HTTPException(status_code=err.status_code, detail=_to_error(err)) from err


def _to_error(err: PlaygroundError) -> dict[str, Any]:
    return ErrorResponse(
        error_type=err.error_type,
        message=err.message,
        detail=err.detail,
    ).model_dump()
