"""OpenDataLoader-PDF Testing Playground — Reflex app entry point."""

from __future__ import annotations

import reflex as rx

from .components import config_sidebar, metrics_bar, results_panel, workspace
from .state import State


def _top_bar() -> rx.Component:
    return rx.hstack(
        rx.hstack(
            rx.icon("file-scan", size=22, color=rx.color("accent", 9)),
            rx.heading("OpenDataLoader-PDF Playground", size="4"),
            spacing="2",
            align="center",
        ),
        rx.spacer(),
        rx.badge(
            rx.cond(
                State.backend_healthy,
                rx.hstack(rx.icon("circle-check", size=14), rx.text("backend: healthy"), spacing="1"),
                rx.hstack(rx.icon("circle-alert", size=14), rx.text("backend: offline"), spacing="1"),
            ),
            color_scheme=rx.cond(State.backend_healthy, "grass", "tomato"),
            variant="soft",
            size="2",
        ),
        rx.color_mode.button(),
        width="100%",
        height="56px",
        padding_x="1rem",
        align="center",
        border_bottom=f"1px solid {rx.color('gray', 5)}",
    )


def _main_area() -> rx.Component:
    """Metrics bar on top; split view (PDF | results) below."""
    return rx.vstack(
        rx.box(metrics_bar(), width="100%", padding="0.75rem 1rem 0 1rem"),
        rx.grid(
            rx.box(
                workspace(),
                border_right=f"1px solid {rx.color('gray', 5)}",
                height="100%",
                overflow="hidden",
            ),
            rx.box(results_panel(), height="100%", overflow="hidden"),
            grid_template_columns="1fr 1fr",
            width="100%",
            flex="1",
            min_height="0",
        ),
        spacing="2",
        width="100%",
        height="calc(100vh - 56px)",
        align="stretch",
    )


def index() -> rx.Component:
    return rx.vstack(
        _top_bar(),
        rx.hstack(
            config_sidebar(),
            _main_area(),
            spacing="0",
            width="100%",
            align="stretch",
        ),
        spacing="0",
        width="100%",
        min_height="100vh",
        align="stretch",
    )


app = rx.App(
    theme=rx.theme(appearance="light", accent_color="grass", radius="medium"),
)
app.add_page(index, route="/", title="OpenDataLoader-PDF Playground", on_load=State.on_load)
