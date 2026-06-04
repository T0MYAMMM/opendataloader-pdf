# OpenDataLoader-PDF Testing Playground — Product & Architecture

> Phase 1 deliverable: Product Requirements (PRD), Roadmap, Low-Level
> Architecture, and the Backend↔Frontend data contract.

## 1. Problem & Goal

`opendataloader-pdf` is a Java engine (wrapped by a thin Python package) that
turns PDFs into structured JSON / Markdown / HTML / text plus extracted images.
Researchers currently exercise it from the CLI, which makes it hard to *compare*
configurations, *inspect* the structured output next to the original page, and
*measure* extraction speed.

The **Testing Playground** is a containerized web app that wraps the library
behind a clean API and a visual UI so a user can:

- Upload a PDF (drag & drop).
- Tune extraction parameters (reading order, table method, page range, image
  mode, OCR/hybrid backend, content-safety filters, …).
- Inspect results in a split view: original PDF on the left, extraction tabs
  (Text / Markdown / HTML / Structured JSON / Images / RAG Chunks) on the right.
- Read a **performance bar**: wall-clock processing time, time-per-page, peak
  child-process (JVM) memory, element counts, and output size.
- Experiment with **chunking strategies** for RAG/LLM pipelines.

## 2. Personas

| Persona | Needs |
|---|---|
| ML/RAG engineer | Chunk PDFs, eyeball reading order, copy Markdown/JSON. |
| QA / library maintainer | Regression-eyeball new options, compare timings. |
| Evaluator / buyer | Quick "does it handle my document?" smoke test. |

## 3. Functional Requirements

### F1 — Upload
- Drag-and-drop or file picker, single PDF, configurable max size (default 50 MB).
- Reject non-PDF (magic-byte check) with a clear message.

### F2 — Extraction configuration
Exposed as a typed config (see `ExtractionConfig`). Mirrors the library's CLI
options that are meaningful in a single-file, in-memory context:
- **Output kinds**: json, text, markdown, html (always produces json internally
  for the structured view + metrics).
- **Reading order**: `xycut` | `off`.
- **Table method**: `default` | `cluster`.
- **Page range**: e.g. `1,3,5-7`.
- **Images**: `off` | `embedded` | `external` + `png|jpeg`.
- **Toggles**: keep line breaks, use struct tree, include header/footer,
  detect strikethrough, sanitize, markdown-with-html.
- **Content-safety-off**: multi-select (`hidden-text`, `off-page`, `tiny`,
  `hidden-ocg`, `all`).
- **Password** for encrypted PDFs.
- **Threads** (per-page parallelism, experimental).
- **Hybrid backend** (`off` | `docling-fast` | `hancom-ai`) + URL — advanced.

### F3 — Chunking (RAG)
Implemented in Python on top of the JSON output:
- `by_element` — one chunk per semantic block (heading/paragraph/list/table).
- `by_page` — one chunk per page.
- `fixed_size` — token-ish char windows with overlap.
Each chunk carries metadata (type, page, bbox, source).

### F4 — Results presentation
Split view; tabs for Text / Markdown (rendered) / HTML / JSON tree / Images /
Chunks. Structured-element summary (counts per type).

### F5 — Performance metrics
`processing_time_ms`, `time_per_page_ms`, `peak_child_memory_mb`
(`RUSAGE_CHILDREN.ru_maxrss`, captures the JVM), `output_size_bytes`,
`element_count`, `page_count`.

### F6 — Graceful errors
Encrypted-without-password, corrupt, unsupported, timeout — mapped to typed
error responses surfaced clearly in the UI.

## 4. Non-Functional Requirements
- Non-blocking API: blocking JVM subprocess runs in a thread pool.
- Type hints everywhere (PEP 484); Pydantic v2 for all schemas.
- Systematic structured logging of pipeline stages.
- Stateless backend; temp files auto-cleaned per request.
- Configurable upload limit & request timeout to survive large PDFs.

## 5. Low-Level Architecture (Clean Architecture)

```
playground/
├── docs/PRD.md                     # this document
├── docker-compose.yml              # orchestrates backend + frontend
├── README.md                       # setup-from-zero
├── backend/                        # FastAPI — clean architecture
│   ├── app/
│   │   ├── main.py                 # app factory, CORS, limits, exception handlers
│   │   ├── config.py               # Settings (pydantic-settings)
│   │   ├── api/
│   │   │   ├── routes/health.py
│   │   │   └── routes/extraction.py
│   │   ├── domain/                 # framework-free core
│   │   │   ├── models.py           # Pydantic schemas (contract)
│   │   │   └── exceptions.py       # domain error types
│   │   ├── services/               # use-cases / adapters
│   │   │   ├── storage.py          # temp-file lifecycle
│   │   │   ├── pdf_processor.py    # adapter over opendataloader_pdf.convert
│   │   │   ├── chunking.py         # RAG chunkers (pure functions)
│   │   │   └── metrics.py          # timing + RUSAGE memory
│   │   └── core/logging.py
│   ├── requirements.txt
│   └── Dockerfile.backend
└── frontend/                       # Reflex (pure-Python web)
    ├── rxconfig.py
    ├── requirements.txt
    ├── Dockerfile.frontend
    └── playground_ui/
        ├── playground_ui.py        # page assembly + app
        ├── state.py                # State: upload, call API, hold results
        ├── api_client.py           # httpx client to backend
        └── components/             # sidebar, workspace, results, metrics
```

Dependency direction: `api → services → domain`. The `domain` layer never
imports FastAPI or the library; `pdf_processor` is the only module that touches
`opendataloader_pdf`, so the engine can be swapped or mocked in tests.

## 6. Backend ↔ Frontend Data Contract

**`POST /api/extract`** — `multipart/form-data`:
- `file`: the PDF (binary).
- `config`: JSON string validated into `ExtractionConfig`.

Returns `ExtractionResponse` (JSON):
```jsonc
{
  "filename": "report.pdf",
  "metadata": { "author": "...", "title": "...", "page_count": 12, ... },
  "outputs": { "json": {...}, "text": "...", "markdown": "...", "html": "..." },
  "element_summary": { "paragraph": 80, "heading": 12, "table": 3, ... },
  "chunks": [ { "text": "...", "metadata": {...} } ],
  "metrics": { "processing_time_ms": 812.4, "time_per_page_ms": 67.7, ... },
  "warnings": ["..."]
}
```
On failure → HTTP 4xx/5xx with `ErrorResponse`
`{ "error_type": "encrypted_pdf", "message": "...", "detail": "..." }`.

**`GET /api/config/options`** — defaults + enum choices so the UI builds its
sidebar from a single source of truth.

**`GET /api/health`** — liveness (`java -version` reachable, library importable).

Large outputs stream over chunked HTTP; the UI shows a progress/loading state
while the request is in flight.

## 7. Roadmap

| Milestone | Scope |
|---|---|
| **M0 — Skeleton** | Repo layout, Docker scaffolding, health endpoint, empty UI shell. |
| **M1 — Core extraction** | `/api/extract` (json/text/markdown/html), temp-file lifecycle, metrics, graceful errors. |
| **M2 — UI** | Upload, config sidebar, split-view tabs, metrics bar, loading states. |
| **M3 — RAG chunking** | Chunk strategies + Chunks tab. |
| **M4 — Advanced** | Images tab, hybrid-backend options, content-safety filters, page ranges. |
| **M5 — Hardening** | Limits/timeouts, tests, README, compose polish. |
