"""Domain-level exceptions mapped to graceful HTTP responses at the edge.

Keeping these framework-free means services can raise meaningful errors without
depending on FastAPI; the API layer translates them into ``ErrorResponse``
payloads with appropriate status codes.
"""

from __future__ import annotations

from typing import Optional


class PlaygroundError(Exception):
    """Base class for all expected, user-facing errors.

    Attributes:
        error_type: Stable machine code surfaced to the frontend.
        message: Human-friendly summary safe to show in the UI.
        detail: Optional extra context (e.g. engine stderr tail).
        status_code: HTTP status the API layer should return.
    """

    error_type: str = "playground_error"
    status_code: int = 400

    def __init__(self, message: str, detail: Optional[str] = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail


class InvalidPdfError(PlaygroundError):
    error_type = "invalid_pdf"
    status_code = 415


class EncryptedPdfError(PlaygroundError):
    error_type = "encrypted_pdf"
    status_code = 422


class FileTooLargeError(PlaygroundError):
    error_type = "file_too_large"
    status_code = 413


class ProcessingTimeoutError(PlaygroundError):
    error_type = "processing_timeout"
    status_code = 504


class ExtractionFailedError(PlaygroundError):
    """The engine ran but returned a non-zero exit / produced no output."""

    error_type = "extraction_failed"
    status_code = 500
