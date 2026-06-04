# OpenDataLoader-PDF Testing Playground

A containerized web app for **inference, performance evaluation, and feature
testing** of the [`opendataloader-pdf`](https://pypi.org/project/opendataloader-pdf/)
library. Upload a PDF, tune extraction parameters, and inspect the structured
results (text / Markdown / HTML / JSON / images / RAG chunks) side-by-side with
the original — plus a live performance bar (timing, per-page speed, peak JVM
memory, element counts, output size).

| | |
|---|---|
| **Engine** | `opendataloader-pdf` (Java CLI wrapped in Python; needs a JRE) |
| **Backend** | FastAPI — clean architecture, async, multipart upload, Pydantic v2 |
| **Frontend** | Reflex — pure-Python web UI |
| **Deploy** | Docker + Docker Compose |

> Design docs: [`docs/PRD.md`](docs/PRD.md) (product + architecture + API
> contract) and [`docs/UI_DESIGN.md`](docs/UI_DESIGN.md) (UI/UX).

---

## Features

- **Drag-and-drop upload** with magic-byte PDF validation and a size cap.
- **Configuration sidebar** mirroring the engine's options: output kinds,
  reading order, table method, page range, image mode/format, content-safety
  filters, struct-tree, header/footer, strikethrough, PII sanitization,
  threads, and the hybrid/OCR backend.
- **Split-view results**: original PDF preview on the left; tabbed extraction
  output (Text, Markdown, HTML, JSON tree, Images, RAG Chunks) on the right.
- **Performance metrics bar**: processing time, time-per-page, peak child-process
  (JVM) memory, element count, page count, JSON output size.
- **RAG chunking** with `by_element`, `by_page`, and `fixed_size` (overlap)
  strategies, each chunk carrying type/page/bbox metadata.
- **Graceful errors** for encrypted, corrupt, oversized, unsupported, or
  timed-out documents — surfaced clearly in the UI.

---

## Quick start (Docker — recommended)

Prerequisites: Docker + Docker Compose.

```bash
cd playground
docker compose up --build
```

Then open **http://localhost:3000**.

- Frontend (Reflex UI): http://localhost:3000
- Backend (FastAPI, OpenAPI docs): http://localhost:8000/docs

Stop with `Ctrl-C`, then `docker compose down`.

---

## Local development (without Docker)

You need **Python 3.11+** and a **Java runtime (JRE 11+)** on your `PATH`
(`java -version` must work — the engine shells out to the bundled JAR).

### 1. Backend

```bash
cd playground/backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Sanity check:

```bash
curl http://localhost:8000/api/health
# {"status":"healthy","java_available":true,"library_importable":true,...}
```

Run the tests (engine mocked where needed):

```bash
cd playground/backend && source .venv/bin/activate
pytest -q
```

### 2. Frontend

```bash
cd playground/frontend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export PLAYGROUND_BACKEND_URL=http://localhost:8000
reflex init      # first run only: fetches the Reflex toolchain
reflex run
```

Open http://localhost:3000.

---

## API

`POST /api/extract` — `multipart/form-data`:

| field | type | description |
|---|---|---|
| `file` | binary | the PDF |
| `config` | string | JSON-encoded `ExtractionConfig` |

```bash
curl -X POST http://localhost:8000/api/extract \
  -F 'file=@../samples/pdf/lorem.pdf' \
  -F 'config={"formats":["json","text","markdown"],"reading_order":"xycut",
              "chunking":{"enabled":true,"strategy":"by_element"}}'
```

Returns an `ExtractionResponse` (`outputs`, `metadata`, `element_summary`,
`chunks`, `images`, `metrics`, `warnings`). See
[`docs/PRD.md` §6](docs/PRD.md) for the full contract and `GET /api/config/options`
for enum choices + defaults.

---

## Configuration

All backend settings are env vars (prefix `PLAYGROUND_`); see
[`.env.example`](.env.example) and `backend/app/config.py`:

| Variable | Default | Meaning |
|---|---|---|
| `PLAYGROUND_MAX_UPLOAD_BYTES` | `52428800` (50 MB) | Upload size cap. |
| `PLAYGROUND_EXTRACTION_TIMEOUT_SECONDS` | `300` | Per-extraction timeout (0 = off). |
| `PLAYGROUND_WORKER_THREADS` | `4` | Thread pool for the blocking JVM subprocess. |
| `PLAYGROUND_LOG_LEVEL` | `INFO` | Log verbosity. |
| `PLAYGROUND_CORS_ORIGINS` | `["*"]` | Allowed CORS origins (JSON list). |

Frontend: `PLAYGROUND_BACKEND_URL` (server-side → FastAPI) and `REFLEX_API_URL`
(browser → Reflex event backend).

---

## Architecture (Clean Architecture)

```
api (routes)  ->  services (use-cases/adapters)  ->  domain (models/exceptions)
```

The `domain` layer is framework-free; `services/pdf_processor.py` is the only
module that imports the engine, so it can be mocked in tests or swapped without
touching the API. Blocking JVM work runs in a thread pool with a timeout so the
event loop is never blocked. See [`docs/PRD.md`](docs/PRD.md) for the full
directory map and roadmap.

### Notes & gotchas

- **Java is required** — the Python package wraps a Java CLI. The backend image
  installs a headless JRE; local dev needs `java` on `PATH`.
- **Peak memory** is measured via `RUSAGE_CHILDREN`, which captures the JVM
  subprocess. The measured section is lock-serialized so concurrent requests
  don't pollute each other's reading (see `services/metrics.py`).
- **Hybrid/OCR backends** (`docling-fast`, `hancom-ai`) require a separate
  running server and are exposed as advanced options; enrichments only run in
  `--hybrid-mode full`.
```
