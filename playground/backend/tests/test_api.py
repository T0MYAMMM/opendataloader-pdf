"""API-level tests. The engine is mocked so these run without Java/the JAR."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.domain.exceptions import EncryptedPdfError
from app.domain.models import (
    DocumentMetadata,
    ExtractionResponse,
    Outputs,
    PerformanceMetrics,
)
from app.main import app

client = TestClient(app)

_PDF_BYTES = b"%PDF-1.7\n%fake minimal pdf for upload validation\n"


def _fake_response(filename: str) -> ExtractionResponse:
    return ExtractionResponse(
        filename=filename,
        metadata=DocumentMetadata(file_name=filename, page_count=1, author="tester"),
        outputs=Outputs(text="hello", markdown="# hello", json_doc={"kids": []}),
        element_summary={"paragraph": 1},
        metrics=PerformanceMetrics(
            processing_time_ms=12.3,
            time_per_page_ms=12.3,
            output_size_bytes=42,
            element_count=1,
            page_count=1,
        ),
    )


def test_config_options() -> None:
    resp = client.get("/api/config/options")
    assert resp.status_code == 200
    body = resp.json()
    assert "json" in body["formats"]
    assert "xycut" in body["reading_order"]
    assert "defaults" in body


def test_extract_happy_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.api.routes.extraction.pdf_processor.process_pdf",
        lambda filename, data, config: _fake_response(filename),
    )
    resp = client.post(
        "/api/extract",
        files={"file": ("doc.pdf", _PDF_BYTES, "application/pdf")},
        data={"config": json.dumps({"formats": ["json", "text", "markdown"]})},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["filename"] == "doc.pdf"
    assert body["metrics"]["element_count"] == 1


def test_extract_invalid_config() -> None:
    resp = client.post(
        "/api/extract",
        files={"file": ("doc.pdf", _PDF_BYTES, "application/pdf")},
        data={"config": json.dumps({"reading_order": "not-a-real-value"})},
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["error_type"] == "invalid_config"


def test_extract_encrypted_pdf_maps_gracefully(monkeypatch: pytest.MonkeyPatch) -> None:
    def _raise(filename: str, data: bytes, config: object) -> ExtractionResponse:
        raise EncryptedPdfError("Encrypted!", detail="bad password")

    monkeypatch.setattr(
        "app.api.routes.extraction.pdf_processor.process_pdf", _raise
    )
    resp = client.post(
        "/api/extract",
        files={"file": ("doc.pdf", _PDF_BYTES, "application/pdf")},
        data={"config": "{}"},
    )
    assert resp.status_code == 422
    assert resp.json()["detail"]["error_type"] == "encrypted_pdf"
