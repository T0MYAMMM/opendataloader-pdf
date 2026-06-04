"""Pydantic v2 schemas — the API contract shared with the frontend.

This module is framework-free (no FastAPI imports) so it can be reused by
clients, tests, and the document-processing services.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

# --------------------------------------------------------------------------- #
# Enums mirroring the opendataloader-pdf CLI option value-sets.
# --------------------------------------------------------------------------- #


class OutputKind(str, Enum):
    """Output file kinds the engine can render."""

    json = "json"
    text = "text"
    markdown = "markdown"
    html = "html"


class ReadingOrder(str, Enum):
    xycut = "xycut"
    off = "off"


class TableMethod(str, Enum):
    default = "default"
    cluster = "cluster"


class ImageOutput(str, Enum):
    off = "off"
    embedded = "embedded"
    external = "external"


class ImageFormat(str, Enum):
    png = "png"
    jpeg = "jpeg"


class ContentSafetyFilter(str, Enum):
    all = "all"
    hidden_text = "hidden-text"
    off_page = "off-page"
    tiny = "tiny"
    hidden_ocg = "hidden-ocg"


class HybridBackend(str, Enum):
    off = "off"
    docling_fast = "docling-fast"
    hancom_ai = "hancom-ai"


class HybridMode(str, Enum):
    auto = "auto"
    full = "full"


class ChunkStrategy(str, Enum):
    """RAG chunking strategies implemented on top of the JSON output."""

    by_element = "by_element"
    by_page = "by_page"
    fixed_size = "fixed_size"


# --------------------------------------------------------------------------- #
# Request: extraction configuration.
# --------------------------------------------------------------------------- #


class ChunkingConfig(BaseModel):
    """Configuration for the (optional) RAG chunking pass."""

    enabled: bool = False
    strategy: ChunkStrategy = ChunkStrategy.by_element
    chunk_size: int = Field(
        default=1000,
        ge=100,
        le=20000,
        description="Target characters per chunk (fixed_size strategy).",
    )
    overlap: int = Field(
        default=100,
        ge=0,
        le=5000,
        description="Character overlap between consecutive fixed_size chunks.",
    )


class ExtractionConfig(BaseModel):
    """Validated tuning parameters for a single extraction request.

    Maps 1:1 onto the relevant ``opendataloader_pdf.convert`` arguments, with a
    couple of playground-only additions (chunking). Unknown fields are rejected
    so the frontend and backend cannot silently drift.
    """

    model_config = {"extra": "forbid"}

    # Output selection -------------------------------------------------------
    formats: list[OutputKind] = Field(
        default_factory=lambda: [OutputKind.json, OutputKind.text, OutputKind.markdown],
        description="Which output kinds to render. 'json' is always produced "
        "internally for the structured view and metrics.",
    )

    # Layout / structure -----------------------------------------------------
    reading_order: ReadingOrder = ReadingOrder.xycut
    table_method: TableMethod = TableMethod.default
    use_struct_tree: bool = False
    pages: Optional[str] = Field(
        default=None,
        description='Page selection, e.g. "1,3,5-7". None = all pages.',
    )

    # Text behaviour ---------------------------------------------------------
    keep_line_breaks: bool = False
    include_header_footer: bool = False
    detect_strikethrough: bool = False
    sanitize: bool = False
    markdown_with_html: bool = False
    replace_invalid_chars: Optional[str] = None

    # Images -----------------------------------------------------------------
    image_output: ImageOutput = ImageOutput.embedded
    image_format: ImageFormat = ImageFormat.png

    # Safety / security ------------------------------------------------------
    content_safety_off: list[ContentSafetyFilter] = Field(default_factory=list)
    password: Optional[str] = Field(default=None, repr=False)

    # Performance ------------------------------------------------------------
    threads: int = Field(default=1, ge=1, le=64)

    # Hybrid backend (advanced) ---------------------------------------------
    hybrid: HybridBackend = HybridBackend.off
    hybrid_mode: HybridMode = HybridMode.auto
    hybrid_url: Optional[str] = None

    # RAG --------------------------------------------------------------------
    chunking: ChunkingConfig = Field(default_factory=ChunkingConfig)

    @field_validator("pages")
    @classmethod
    def _validate_pages(cls, value: Optional[str]) -> Optional[str]:
        if value is None or value.strip() == "":
            return None
        cleaned = value.replace(" ", "")
        for part in cleaned.split(","):
            if not part:
                continue
            if "-" in part:
                bounds = part.split("-")
                if len(bounds) != 2 or not all(b.isdigit() for b in bounds):
                    raise ValueError(f"Invalid page range segment: '{part}'")
            elif not part.isdigit():
                raise ValueError(f"Invalid page segment: '{part}'")
        return cleaned


# --------------------------------------------------------------------------- #
# Response.
# --------------------------------------------------------------------------- #


class DocumentMetadata(BaseModel):
    """Metadata lifted from the engine's JSON output header."""

    file_name: Optional[str] = None
    title: Optional[str] = None
    author: Optional[str] = None
    page_count: int = 0
    creation_date: Optional[str] = None
    modification_date: Optional[str] = None


class Chunk(BaseModel):
    """A single RAG chunk."""

    index: int
    text: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ExtractedImage(BaseModel):
    """An extracted image (base64 data URI) plus its placement."""

    page: Optional[int] = None
    data_uri: str
    bounding_box: Optional[list[float]] = None


class PerformanceMetrics(BaseModel):
    """Timing / size / memory metrics for one extraction."""

    processing_time_ms: float
    time_per_page_ms: float
    peak_child_memory_mb: Optional[float] = None
    output_size_bytes: int
    element_count: int
    page_count: int


class Outputs(BaseModel):
    """Rendered outputs keyed by kind. ``json_doc`` is the parsed structure."""

    text: Optional[str] = None
    markdown: Optional[str] = None
    html: Optional[str] = None
    json_doc: Optional[dict[str, Any]] = None


class ExtractionResponse(BaseModel):
    """Successful extraction result returned to the frontend."""

    filename: str
    metadata: DocumentMetadata
    outputs: Outputs
    element_summary: dict[str, int] = Field(default_factory=dict)
    chunks: list[Chunk] = Field(default_factory=list)
    images: list[ExtractedImage] = Field(default_factory=list)
    metrics: PerformanceMetrics
    warnings: list[str] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Structured error payload (graceful failure surface for the UI)."""

    error_type: str
    message: str
    detail: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    java_available: bool
    library_importable: bool
    version: str
