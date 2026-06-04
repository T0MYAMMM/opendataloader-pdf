"""Results panel: tabbed view of every extraction output."""

from __future__ import annotations

import reflex as rx

from ..state import State


def _empty(message: str) -> rx.Component:
    return rx.center(
        rx.text(message, color=rx.color("gray", 9), size="2"),
        height="100%",
        padding="2rem",
    )


def _text_tab() -> rx.Component:
    return rx.cond(
        State.text_output != "",
        rx.text_area(
            value=State.text_output,
            read_only=True,
            width="100%",
            height="100%",
            font_family="monospace",
            font_size="0.8rem",
        ),
        _empty("Enable the 'text' output kind and run an extraction."),
    )


def _markdown_tab() -> rx.Component:
    return rx.cond(
        State.markdown_output != "",
        rx.scroll_area(rx.markdown(State.markdown_output), height="100%", padding="0.5rem"),
        _empty("Enable the 'markdown' output kind and run an extraction."),
    )


def _html_tab() -> rx.Component:
    return rx.cond(
        State.html_output != "",
        rx.scroll_area(rx.html(State.html_output), height="100%", padding="0.5rem"),
        _empty("Enable the 'html' output kind and run an extraction."),
    )


def _json_tab() -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.text("Structured elements", size="1", weight="bold"),
            rx.spacer(),
            rx.foreach(
                State.element_rows,
                lambda row: rx.badge(f"{row[0]}: {row[1]}", variant="soft", size="1"),
            ),
            wrap="wrap",
            width="100%",
            spacing="1",
        ),
        rx.divider(),
        rx.cond(
            State.json_output != "",
            rx.scroll_area(
                rx.code_block(State.json_output, language="json", wrap_long_lines=True),
                height="100%",
            ),
            _empty("Run an extraction to see the structured JSON."),
        ),
        spacing="2",
        height="100%",
        width="100%",
        align="stretch",
    )


def _images_tab() -> rx.Component:
    return rx.cond(
        State.images.length() > 0,
        rx.scroll_area(
            rx.flex(
                rx.foreach(
                    State.images,
                    lambda uri: rx.image(
                        src=uri,
                        max_width="220px",
                        border=f"1px solid {rx.color('gray', 5)}",
                        border_radius="6px",
                        margin="4px",
                    ),
                ),
                wrap="wrap",
            ),
            height="100%",
        ),
        _empty("No embedded images. Set Image output to 'embedded' and run."),
    )


def _chunk_card(chunk: rx.Var) -> rx.Component:
    return rx.accordion.item(
        header=rx.hstack(
            rx.badge(f"#{chunk['index']}", color_scheme="grass"),
            rx.text(chunk["text"].to_string()[0:60], size="1", color=rx.color("gray", 11)),
            spacing="2",
            align="center",
        ),
        content=rx.vstack(
            rx.text(chunk["text"], size="2", white_space="pre-wrap"),
            rx.code(chunk["metadata"].to_string(), size="1"),
            spacing="2",
            align="stretch",
        ),
    )


def _chunks_tab() -> rx.Component:
    return rx.cond(
        State.chunk_count > 0,
        rx.scroll_area(
            rx.accordion.root(
                rx.foreach(State.chunks, _chunk_card),
                collapsible=True,
                variant="soft",
                width="100%",
            ),
            height="100%",
        ),
        _empty("Enable RAG chunking in the sidebar, then run an extraction."),
    )


def _error_banner() -> rx.Component:
    return rx.cond(
        State.has_error,
        rx.callout(
            rx.vstack(
                rx.text(State.error_message, weight="bold"),
                rx.cond(
                    State.error_detail != "",
                    rx.text(State.error_detail, size="1", color=rx.color("gray", 11)),
                ),
                spacing="1",
                align="start",
            ),
            icon="triangle-alert",
            color_scheme="red",
            width="100%",
            margin_bottom="0.5rem",
        ),
    )


def _tab(value: str, label: str, icon: str) -> rx.Component:
    return rx.tabs.trigger(rx.hstack(rx.icon(icon, size=14), rx.text(label), spacing="1"), value=value)


def results_panel() -> rx.Component:
    return rx.vstack(
        rx.heading("Extraction Results", size="3"),
        _error_banner(),
        rx.cond(
            State.is_processing,
            rx.center(
                rx.vstack(rx.spinner(size="3"), rx.text("Running engine…"), align="center"),
                height="100%",
            ),
            rx.tabs.root(
                rx.tabs.list(
                    _tab("text", "Text", "type"),
                    _tab("markdown", "Markdown", "file-text"),
                    _tab("html", "HTML", "code"),
                    _tab("json", "JSON", "braces"),
                    _tab("images", "Images", "image"),
                    _tab("chunks", "Chunks", "boxes"),
                ),
                rx.box(
                    rx.tabs.content(_text_tab(), value="text", height="100%"),
                    rx.tabs.content(_markdown_tab(), value="markdown", height="100%"),
                    rx.tabs.content(_html_tab(), value="html", height="100%"),
                    rx.tabs.content(_json_tab(), value="json", height="100%"),
                    rx.tabs.content(_images_tab(), value="images", height="100%"),
                    rx.tabs.content(_chunks_tab(), value="chunks", height="100%"),
                    flex="1",
                    width="100%",
                    overflow="hidden",
                ),
                value=State.active_tab,
                on_change=State.set_active_tab,
                width="100%",
                height="100%",
                display="flex",
                flex_direction="column",
            ),
        ),
        spacing="3",
        align="stretch",
        height="100%",
        width="100%",
        padding="1rem",
    )
