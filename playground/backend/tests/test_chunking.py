"""Unit tests for the pure chunking functions."""

from __future__ import annotations

from app.domain.models import ChunkingConfig, ChunkStrategy
from app.services import chunking

_DOC = {
    "file name": "sample.pdf",
    "number of pages": 2,
    "kids": [
        {"type": "heading", "page number": 1, "content": "Title", "bounding box": [0, 0, 1, 1]},
        {"type": "paragraph", "page number": 1, "content": "Hello world. " * 10},
        {"type": "paragraph", "page number": 2, "content": "Second page text."},
        {"type": "image", "page number": 2, "bounding box": [0, 0, 1, 1]},
    ],
}


def test_by_element_skips_non_text() -> None:
    chunks = chunking.chunk_by_element(_DOC, "sample.pdf")
    assert len(chunks) == 3  # heading + 2 paragraphs, image excluded
    assert chunks[0].text == "Title"
    assert chunks[0].metadata["page"] == 1


def test_by_page_groups_by_page() -> None:
    chunks = chunking.chunk_by_page(_DOC, "sample.pdf")
    assert len(chunks) == 2
    assert chunks[1].metadata["page"] == 2
    assert "Second page text." in chunks[1].text


def test_fixed_size_overlaps() -> None:
    chunks = chunking.chunk_fixed_size(_DOC, "sample.pdf", size=50, overlap=10)
    assert len(chunks) > 1
    assert all(len(c.text) <= 50 for c in chunks)


def test_build_chunks_disabled_returns_empty() -> None:
    cfg = ChunkingConfig(enabled=False)
    assert chunking.build_chunks(_DOC, "sample.pdf", cfg) == []


def test_build_chunks_dispatch() -> None:
    cfg = ChunkingConfig(enabled=True, strategy=ChunkStrategy.by_page)
    chunks = chunking.build_chunks(_DOC, "sample.pdf", cfg)
    assert len(chunks) == 2
