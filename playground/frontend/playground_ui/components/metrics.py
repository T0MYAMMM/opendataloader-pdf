"""Performance metrics bar."""

from __future__ import annotations

import reflex as rx

from ..state import State


def _stat(icon: str, label: str, value: rx.Var | str, suffix: str = "") -> rx.Component:
    return rx.card(
        rx.hstack(
            rx.icon(icon, size=18, color=rx.color("accent", 9)),
            rx.vstack(
                rx.text(label, size="1", color=rx.color("gray", 10)),
                rx.text(rx.cond(value, f"{value}{suffix}", "—"), size="3", weight="bold"),
                spacing="0",
                align="start",
            ),
            spacing="2",
            align="center",
        ),
        padding="0.6rem 0.9rem",
        size="1",
    )


def metrics_bar() -> rx.Component:
    """Row of metric stat cards; muted until the first result arrives."""
    m = State.metrics
    return rx.box(
        rx.cond(
            State.has_result,
            rx.hstack(
                _stat("timer", "Processing", m["processing_time_ms"], " ms"),
                _stat("gauge", "Per page", m["time_per_page_ms"], " ms"),
                _stat("memory-stick", "Peak JVM mem", m["peak_child_memory_mb"], " MB"),
                _stat("shapes", "Elements", m["element_count"]),
                _stat("files", "Pages", m["page_count"]),
                _stat("hard-drive", "JSON size", m["output_size_bytes"], " B"),
                spacing="2",
                wrap="wrap",
                width="100%",
            ),
            rx.callout(
                "Run an extraction to see performance metrics.",
                icon="info",
                color_scheme="gray",
                size="1",
            ),
        ),
        width="100%",
    )
