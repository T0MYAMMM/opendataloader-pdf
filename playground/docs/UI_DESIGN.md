# Phase 2 — UI/UX Design (Reflex)

## Layout (3 zones + top bar)

```
┌──────────────────────────────────────────────────────────────────────────┐
│  OpenDataLoader-PDF Playground            [● backend: healthy]   [theme ☾] │  Top bar
├───────────────┬──────────────────────────────────────────────────────────┤
│ CONFIG        │  PERFORMANCE METRICS BAR                                   │
│ SIDEBAR       │  ⏱ 812 ms   📄 67.7 ms/pg   🧠 412 MB   🧩 98 elems  …     │
│               ├───────────────────────────┬──────────────────────────────┤
│ Output kinds  │  WORKSPACE / PDF PREVIEW   │  RESULTS (tabs)              │
│  ☑ json       │                            │  [Text][MD][HTML][JSON]      │
│  ☑ text       │  ┌──────────────────────┐  │  [Images][Chunks]            │
│  ☑ markdown   │  │  drag & drop a PDF    │  │                              │
│  ☐ html       │  │  (or click to browse) │  │  rendered result for the     │
│               │  │                       │  │  active tab                  │
│ Reading order │  │  ── once uploaded ──  │  │                              │
│  (xycut ▾)    │  │  <embedded PDF view>  │  │                              │
│ Table method  │  │                       │  │                              │
│ Page range    │  └──────────────────────┘  │                              │
│ Images …      │   report.pdf · 1.2 MB      │                              │
│ Toggles …     │                            │                              │
│ Chunking …    │                            │                              │
│ [ Run ▶ ]     │                            │                              │
└───────────────┴───────────────────────────┴──────────────────────────────┘
```

## Components (Reflex)

- `top_bar()` — title, live backend-health badge (polls `/api/health`), theme toggle.
- `config_sidebar()` — bound to `State`; output-kind checkboxes, selects
  (reading order, table method, image mode/format), page-range input, advanced
  accordion (content-safety, hybrid, threads, password), chunking accordion,
  and the **Run** button (disabled until a file is staged).
- `workspace()` — `rx.upload` drop zone; after upload shows filename/size and an
  inline PDF preview (`<iframe>` of an object URL / base64 data URL).
- `results_panel()` — `rx.tabs` with:
  - **Text** — monospace `rx.text_area` (read-only).
  - **Markdown** — `rx.markdown` rendered view.
  - **HTML** — rendered via `rx.html`.
  - **JSON** — collapsible tree (recursive component) + raw code view.
  - **Images** — gallery of extracted/embedded images.
  - **Chunks** — accordion, one item per RAG chunk with metadata badges.
- `metrics_bar()` — stat cards (time, time/page, memory, elements, output size,
  page count). Greyed until first result.
- `error_banner()` — red callout bound to `State.error`, shows
  friendly message + details for encrypted/corrupt/timeout failures.

## State management flow

`State` (single Reflex state class) holds:
- **config fields** — one attribute per option, edited live by the sidebar.
- **upload buffer** — `uploaded_filename`, `uploaded_bytes_b64`, `file_size`.
- **lifecycle** — `is_processing: bool`, `error: str`, `active_tab: str`,
  `backend_healthy: bool`.
- **results** — `text_output`, `markdown_output`, `html_output`,
  `json_output` (str), `images`, `chunks`, `metrics`, `element_summary`.

Flow:
1. `handle_upload` (async event from `rx.upload`) reads bytes → stores b64 +
   filename, renders preview.
2. `run_extraction` (async): set `is_processing=True`, build the config dict
   from state fields, POST multipart to backend via `api_client`, populate the
   result fields, clear/raise `error`, `is_processing=False`.
3. Sidebar widgets are two-way bound (`value=State.x`,
   `on_change=State.set_x`), so changing a control just mutates state; nothing
   recomputes until **Run** is pressed (keeps the JVM from firing on every keystroke).
4. A background `tick`/on-load event pings `/api/health` to drive the badge.

Loading UX: the Run button shows a spinner; the results panel shows a skeleton
loader while `is_processing`.
