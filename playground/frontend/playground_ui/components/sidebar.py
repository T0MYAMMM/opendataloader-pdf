"""Configuration sidebar: all extraction tuning controls."""

from __future__ import annotations

import reflex as rx

from ..state import State

_OUTPUT_KINDS = ["json", "text", "markdown", "html"]
_SAFETY_FILTERS = ["hidden-text", "off-page", "tiny", "hidden-ocg", "all"]


def _section(title: str, *children: rx.Component) -> rx.Component:
    return rx.vstack(
        rx.text(title, size="1", weight="bold", color=rx.color("gray", 11)),
        *children,
        spacing="2",
        align="stretch",
        width="100%",
    )


def _switch_row(label: str, checked: rx.Var, on_change) -> rx.Component:
    return rx.hstack(
        rx.switch(checked=checked, on_change=on_change, size="1"),
        rx.text(label, size="2"),
        spacing="2",
        align="center",
        width="100%",
    )


def _labeled_select(label: str, items: list[str], value: rx.Var, on_change) -> rx.Component:
    return rx.vstack(
        rx.text(label, size="1", color=rx.color("gray", 10)),
        rx.select(items, value=value, on_change=on_change, width="100%", size="2"),
        spacing="1",
        align="stretch",
        width="100%",
    )


def _format_checkbox(kind: str) -> rx.Component:
    return rx.checkbox(
        kind,
        checked=State.formats.contains(kind),
        on_change=lambda _checked: State.toggle_format(kind),
        size="2",
    )


def _safety_checkbox(value: str) -> rx.Component:
    return rx.checkbox(
        value,
        checked=State.content_safety_off.contains(value),
        on_change=lambda _checked: State.toggle_safety(value),
        size="1",
    )


def _advanced_accordion() -> rx.Component:
    return rx.accordion.root(
        rx.accordion.item(
            header="Advanced",
            content=rx.vstack(
                rx.text("Content-safety filters to disable", size="1", color=rx.color("gray", 10)),
                rx.vstack(*[_safety_checkbox(s) for s in _SAFETY_FILTERS], spacing="1"),
                rx.divider(),
                rx.text("Password (encrypted PDFs)", size="1", color=rx.color("gray", 10)),
                rx.input(
                    placeholder="••••••",
                    type="password",
                    value=State.password,
                    on_change=State.set_password,
                    size="2",
                ),
                rx.text("Threads (experimental)", size="1", color=rx.color("gray", 10)),
                rx.input(
                    type="number",
                    value=State.threads.to_string(),
                    on_change=State.set_threads_value,
                    size="2",
                ),
                rx.divider(),
                _labeled_select(
                    "Hybrid backend", ["off", "docling-fast", "hancom-ai"],
                    State.hybrid, State.set_hybrid,
                ),
                rx.cond(
                    State.hybrid != "off",
                    rx.vstack(
                        _labeled_select(
                            "Hybrid mode", ["auto", "full"],
                            State.hybrid_mode, State.set_hybrid_mode,
                        ),
                        rx.input(
                            placeholder="Hybrid URL (optional)",
                            value=State.hybrid_url,
                            on_change=State.set_hybrid_url,
                            size="2",
                        ),
                        spacing="2",
                        width="100%",
                    ),
                ),
                spacing="2",
                align="stretch",
                padding_y="0.5rem",
            ),
        ),
        collapsible=True,
        width="100%",
        variant="ghost",
    )


def _chunking_accordion() -> rx.Component:
    return rx.accordion.root(
        rx.accordion.item(
            header="RAG Chunking",
            content=rx.vstack(
                rx.checkbox(
                    "Enable chunking",
                    checked=State.chunking_enabled,
                    on_change=State.set_chunking_enabled,
                    size="2",
                ),
                rx.cond(
                    State.chunking_enabled,
                    rx.vstack(
                        _labeled_select(
                            "Strategy", ["by_element", "by_page", "fixed_size"],
                            State.chunk_strategy, State.set_chunk_strategy,
                        ),
                        rx.cond(
                            State.chunk_strategy == "fixed_size",
                            rx.vstack(
                                rx.text("Chunk size (chars)", size="1", color=rx.color("gray", 10)),
                                rx.input(
                                    type="number",
                                    value=State.chunk_size.to_string(),
                                    on_change=State.set_chunk_size_value,
                                    size="2",
                                ),
                                rx.text("Overlap (chars)", size="1", color=rx.color("gray", 10)),
                                rx.input(
                                    type="number",
                                    value=State.chunk_overlap.to_string(),
                                    on_change=State.set_chunk_overlap_value,
                                    size="2",
                                ),
                                spacing="1",
                                width="100%",
                            ),
                        ),
                        spacing="2",
                        width="100%",
                    ),
                ),
                spacing="2",
                align="stretch",
                padding_y="0.5rem",
            ),
        ),
        collapsible=True,
        width="100%",
        variant="ghost",
    )


def config_sidebar() -> rx.Component:
    return rx.scroll_area(
        rx.vstack(
            rx.heading("Configuration", size="4"),
            _section(
                "OUTPUT KINDS",
                rx.vstack(*[_format_checkbox(k) for k in _OUTPUT_KINDS], spacing="1"),
            ),
            rx.divider(),
            _section(
                "LAYOUT",
                _labeled_select(
                    "Reading order", ["xycut", "off"],
                    State.reading_order, State.set_reading_order,
                ),
                _labeled_select(
                    "Table method", ["default", "cluster"],
                    State.table_method, State.set_table_method,
                ),
                rx.vstack(
                    rx.text("Page range (e.g. 1,3,5-7)", size="1", color=rx.color("gray", 10)),
                    rx.input(
                        placeholder="all pages",
                        value=State.pages,
                        on_change=State.set_pages,
                        size="2",
                    ),
                    spacing="1",
                    width="100%",
                ),
            ),
            rx.divider(),
            _section(
                "IMAGES",
                _labeled_select(
                    "Image output", ["off", "embedded", "external"],
                    State.image_output, State.set_image_output,
                ),
                _labeled_select(
                    "Image format", ["png", "jpeg"],
                    State.image_format, State.set_image_format,
                ),
            ),
            rx.divider(),
            _section(
                "TOGGLES",
                _switch_row("Keep line breaks", State.keep_line_breaks, State.set_keep_line_breaks),
                _switch_row("Use struct tree", State.use_struct_tree, State.set_use_struct_tree),
                _switch_row("Header / footer", State.include_header_footer, State.set_include_header_footer),
                _switch_row("Detect strikethrough", State.detect_strikethrough, State.set_detect_strikethrough),
                _switch_row("Sanitize PII", State.sanitize, State.set_sanitize),
                _switch_row("Markdown-with-HTML", State.markdown_with_html, State.set_markdown_with_html),
            ),
            rx.divider(),
            _advanced_accordion(),
            _chunking_accordion(),
            rx.divider(),
            rx.button(
                rx.cond(
                    State.is_processing,
                    rx.hstack(rx.spinner(size="2"), rx.text("Processing…"), spacing="2"),
                    rx.hstack(rx.icon("play", size=16), rx.text("Run extraction"), spacing="2"),
                ),
                on_click=State.run_extraction,
                disabled=~State.has_file | State.is_processing,
                width="100%",
                size="3",
                color_scheme="grass",
            ),
            spacing="3",
            align="stretch",
            padding="1rem",
            width="100%",
        ),
        type="hover",
        scrollbars="vertical",
        height="calc(100vh - 56px)",
        width="300px",
        border_right=f"1px solid {rx.color('gray', 5)}",
    )
