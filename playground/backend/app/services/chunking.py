"""RAG chunking strategies, applied to the engine's JSON output.

Pure functions over the parsed document dict — no I/O, easy to unit-test. The
JSON shape follows ``schema.json``: a top-level object with a ``kids`` array of
content elements, each carrying ``type``, ``page number``, ``bounding box`` and
(for text elements) ``content``.
"""

from __future__ import annotations

from typing import Any

from app.domain.models import Chunk, ChunkingConfig, ChunkStrategy

# Element types that carry user-facing text worth chunking.
_TEXT_TYPES = {"paragraph", "heading", "title", "caption", "list", "footnote", "code"}


def _iter_text_elements(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten the document tree into a reading-order list of text elements."""
    flat: list[dict[str, Any]] = []

    def walk(node: dict[str, Any]) -> None:
        node_type = node.get("type")
        content = node.get("content")
        if node_type in _TEXT_TYPES and isinstance(content, str) and content.strip():
            flat.append(node)
        for child in node.get("kids", []) or []:
            if isinstance(child, dict):
                walk(child)

    for top in doc.get("kids", []) or []:
        if isinstance(top, dict):
            walk(top)
    return flat


def _element_meta(el: dict[str, Any], source: str) -> dict[str, Any]:
    return {
        "type": el.get("type"),
        "page": el.get("page number"),
        "bbox": el.get("bounding box"),
        "source": source,
    }


def chunk_by_element(doc: dict[str, Any], source: str) -> list[Chunk]:
    """One chunk per semantic text element."""
    chunks: list[Chunk] = []
    for el in _iter_text_elements(doc):
        chunks.append(
            Chunk(
                index=len(chunks),
                text=str(el.get("content", "")),
                metadata=_element_meta(el, source),
            )
        )
    return chunks


def chunk_by_page(doc: dict[str, Any], source: str) -> list[Chunk]:
    """One chunk per page, concatenating that page's text elements."""
    pages: dict[int, list[str]] = {}
    for el in _iter_text_elements(doc):
        page = int(el.get("page number") or 0)
        pages.setdefault(page, []).append(str(el.get("content", "")))

    chunks: list[Chunk] = []
    for page in sorted(pages):
        chunks.append(
            Chunk(
                index=len(chunks),
                text="\n\n".join(pages[page]),
                metadata={"type": "page", "page": page, "source": source},
            )
        )
    return chunks


def chunk_fixed_size(doc: dict[str, Any], source: str, size: int, overlap: int) -> list[Chunk]:
    """Sliding character window over the concatenated document text."""
    full_text = "\n\n".join(str(el.get("content", "")) for el in _iter_text_elements(doc))
    if not full_text:
        return []

    step = max(1, size - overlap)
    chunks: list[Chunk] = []
    start = 0
    while start < len(full_text):
        window = full_text[start : start + size]
        chunks.append(
            Chunk(
                index=len(chunks),
                text=window,
                metadata={
                    "type": "fixed_window",
                    "char_start": start,
                    "char_end": min(start + size, len(full_text)),
                    "source": source,
                },
            )
        )
        start += step
    return chunks


def build_chunks(doc: dict[str, Any], source: str, config: ChunkingConfig) -> list[Chunk]:
    """Dispatch to the configured strategy. Returns ``[]`` when disabled."""
    if not config.enabled:
        return []
    if config.strategy is ChunkStrategy.by_element:
        return chunk_by_element(doc, source)
    if config.strategy is ChunkStrategy.by_page:
        return chunk_by_page(doc, source)
    return chunk_fixed_size(doc, source, config.chunk_size, config.overlap)
