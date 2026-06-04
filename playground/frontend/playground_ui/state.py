"""Reflex application state.

A single ``State`` class holds the extraction configuration (edited live by the
sidebar), the staged upload, request lifecycle flags, and the parsed results.
The blocking work happens in the FastAPI backend; here we only marshal config,
call the API, and store what comes back.
"""

from __future__ import annotations

import base64
import json
from typing import Any

import reflex as rx

from . import api_client


class State(rx.State):
    # --- Backend health ----------------------------------------------------
    backend_healthy: bool = False

    # --- Staged upload -----------------------------------------------------
    uploaded_filename: str = ""
    file_size: int = 0
    pdf_data_url: str = ""  # data: URL for the inline preview
    _file_b64: str = ""  # raw base64 of the PDF (backend-only var)

    # --- Extraction configuration (mirrors ExtractionConfig) ---------------
    formats: list[str] = ["json", "text", "markdown"]
    reading_order: str = "xycut"
    table_method: str = "default"
    image_output: str = "embedded"
    image_format: str = "png"
    pages: str = ""
    password: str = ""
    keep_line_breaks: bool = False
    use_struct_tree: bool = False
    include_header_footer: bool = False
    detect_strikethrough: bool = False
    sanitize: bool = False
    markdown_with_html: bool = False
    content_safety_off: list[str] = []
    threads: int = 1
    hybrid: str = "off"
    hybrid_mode: str = "auto"
    hybrid_url: str = ""

    # --- Chunking ----------------------------------------------------------
    chunking_enabled: bool = False
    chunk_strategy: str = "by_element"
    chunk_size: int = 1000
    chunk_overlap: int = 100

    # --- Lifecycle ---------------------------------------------------------
    is_processing: bool = False
    error_type: str = ""
    error_message: str = ""
    error_detail: str = ""
    active_tab: str = "markdown"

    # --- Results -----------------------------------------------------------
    has_result: bool = False
    text_output: str = ""
    markdown_output: str = ""
    html_output: str = ""
    json_output: str = ""
    element_summary: dict[str, int] = {}
    chunks: list[dict[str, Any]] = []
    images: list[str] = []
    metrics: dict[str, Any] = {}
    metadata: dict[str, Any] = {}
    warnings: list[str] = []

    # ----------------------------------------------------------------------
    # Computed vars
    # ----------------------------------------------------------------------
    @rx.var
    def has_file(self) -> bool:
        return bool(self._file_b64)

    @rx.var
    def file_size_label(self) -> str:
        if self.file_size <= 0:
            return ""
        mb = self.file_size / (1024 * 1024)
        if mb >= 1:
            return f"{mb:.2f} MB"
        return f"{self.file_size / 1024:.0f} KB"

    @rx.var
    def has_error(self) -> bool:
        return bool(self.error_message)

    @rx.var
    def element_rows(self) -> list[list[str]]:
        """[type, count] rows for the summary table."""
        return [[k, str(v)] for k, v in sorted(self.element_summary.items())]

    @rx.var
    def chunk_count(self) -> int:
        return len(self.chunks)

    # ----------------------------------------------------------------------
    # Events
    # ----------------------------------------------------------------------
    @rx.event
    async def on_load(self) -> None:
        self.backend_healthy = await api_client.check_health()

    @rx.event
    async def handle_upload(self, files: list[rx.UploadFile]) -> None:
        """Stage the first uploaded PDF in state (base64) for later extraction."""
        if not files:
            return
        upload = files[0]
        data = await upload.read()
        self._file_b64 = base64.b64encode(data).decode("ascii")
        self.uploaded_filename = upload.name or "document.pdf"
        self.file_size = len(data)
        self.pdf_data_url = f"data:application/pdf;base64,{self._file_b64}"
        # Reset any prior result/error when a new file is staged.
        self._reset_result()
        self.error_message = ""

    @rx.event
    def toggle_format(self, value: str) -> None:
        """Toggle membership of an output kind in ``formats``."""
        current = list(self.formats)
        if value in current:
            current.remove(value)
        else:
            current.append(value)
        self.formats = current

    @rx.event
    def toggle_safety(self, value: str) -> None:
        current = list(self.content_safety_off)
        if value in current:
            current.remove(value)
        else:
            current.append(value)
        self.content_safety_off = current

    @rx.event
    def set_active_tab(self, value: str) -> None:
        self.active_tab = value

    # Number inputs emit strings; cast explicitly so the typed int vars stay
    # ints (and ignore transient empty/invalid input gracefully).
    @staticmethod
    def _as_int(value: str, fallback: int) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return fallback

    @rx.event
    def set_threads_value(self, value: str) -> None:
        self.threads = max(1, self._as_int(value, self.threads))

    @rx.event
    def set_chunk_size_value(self, value: str) -> None:
        self.chunk_size = max(100, self._as_int(value, self.chunk_size))

    @rx.event
    def set_chunk_overlap_value(self, value: str) -> None:
        self.chunk_overlap = max(0, self._as_int(value, self.chunk_overlap))

    def _build_config(self) -> dict[str, Any]:
        """Assemble the ExtractionConfig payload from the live state fields."""
        config: dict[str, Any] = {
            "formats": self.formats or ["json"],
            "reading_order": self.reading_order,
            "table_method": self.table_method,
            "image_output": self.image_output,
            "image_format": self.image_format,
            "keep_line_breaks": self.keep_line_breaks,
            "use_struct_tree": self.use_struct_tree,
            "include_header_footer": self.include_header_footer,
            "detect_strikethrough": self.detect_strikethrough,
            "sanitize": self.sanitize,
            "markdown_with_html": self.markdown_with_html,
            "content_safety_off": self.content_safety_off,
            "threads": self.threads,
            "hybrid": self.hybrid,
            "hybrid_mode": self.hybrid_mode,
            "chunking": {
                "enabled": self.chunking_enabled,
                "strategy": self.chunk_strategy,
                "chunk_size": self.chunk_size,
                "overlap": self.chunk_overlap,
            },
        }
        if self.pages.strip():
            config["pages"] = self.pages.strip()
        if self.password:
            config["password"] = self.password
        if self.hybrid != "off" and self.hybrid_url.strip():
            config["hybrid_url"] = self.hybrid_url.strip()
        return config

    def _reset_result(self) -> None:
        self.has_result = False
        self.text_output = ""
        self.markdown_output = ""
        self.html_output = ""
        self.json_output = ""
        self.element_summary = {}
        self.chunks = []
        self.images = []
        self.metrics = {}
        self.metadata = {}
        self.warnings = []

    @rx.event(background=True)
    async def run_extraction(self):
        """Call the backend and populate results. Runs as a background task so
        the spinner/UI stays responsive during the (potentially long) request.
        """
        async with self:
            if not self._file_b64:
                self.error_type = "no_file"
                self.error_message = "Please upload a PDF first."
                return
            self.is_processing = True
            self.error_message = ""
            self.error_type = ""
            self.error_detail = ""
            data = base64.b64decode(self._file_b64)
            filename = self.uploaded_filename
            config = self._build_config()

        ok, payload = await api_client.extract(filename, data, config)

        async with self:
            self.is_processing = False
            if not ok:
                self.error_type = payload.get("error_type", "error")
                self.error_message = payload.get("message", "Extraction failed.")
                self.error_detail = payload.get("detail") or ""
                return
            self._apply_result(payload)

    def _apply_result(self, payload: dict[str, Any]) -> None:
        outputs = payload.get("outputs", {}) or {}
        self.text_output = outputs.get("text") or ""
        self.markdown_output = outputs.get("markdown") or ""
        self.html_output = outputs.get("html") or ""
        json_doc = outputs.get("json_doc")
        self.json_output = json.dumps(json_doc, indent=2, ensure_ascii=False) if json_doc else ""
        self.element_summary = payload.get("element_summary", {}) or {}
        self.chunks = payload.get("chunks", []) or []
        self.images = [img.get("data_uri", "") for img in payload.get("images", []) or []]
        self.metrics = payload.get("metrics", {}) or {}
        self.metadata = payload.get("metadata", {}) or {}
        self.warnings = payload.get("warnings", []) or []
        self.has_result = True
        # Land on a tab that actually has content.
        if self.markdown_output:
            self.active_tab = "markdown"
        elif self.text_output:
            self.active_tab = "text"
        else:
            self.active_tab = "json"
