"""Workspace panel: drag-and-drop upload + inline PDF preview."""

from __future__ import annotations

import reflex as rx

from ..state import State

_UPLOAD_ID = "pdf_upload"


def _dropzone() -> rx.Component:
    return rx.upload.root(
        rx.vstack(
            rx.icon("cloud-upload", size=40, color=rx.color("accent", 9)),
            rx.text("Drag & drop a PDF here", weight="medium"),
            rx.text("or click to browse", size="2", color=rx.color("gray", 10)),
            spacing="2",
            align="center",
            justify="center",
            height="100%",
        ),
        id=_UPLOAD_ID,
        accept={"application/pdf": [".pdf"]},
        max_files=1,
        on_drop=State.handle_upload(rx.upload_files(upload_id=_UPLOAD_ID)),
        border=f"2px dashed {rx.color('accent', 7)}",
        border_radius="12px",
        padding="2rem",
        width="100%",
        height="280px",
        cursor="pointer",
    )


def _preview() -> rx.Component:
    return rx.vstack(
        rx.hstack(
            rx.icon("file-text", size=18),
            rx.text(State.uploaded_filename, weight="medium"),
            rx.badge(State.file_size_label, color_scheme="gray"),
            rx.spacer(),
            rx.button(
                rx.icon("refresh-cw", size=14),
                "Replace",
                on_click=rx.clear_selected_files(_UPLOAD_ID),
                size="1",
                variant="soft",
            ),
            width="100%",
            align="center",
        ),
        rx.el.iframe(
            src=State.pdf_data_url,
            width="100%",
            height="100%",
            style={"border": "none", "borderRadius": "8px", "background": "white"},
        ),
        spacing="2",
        width="100%",
        height="100%",
        align="stretch",
    )


def workspace() -> rx.Component:
    return rx.vstack(
        rx.heading("Source PDF", size="3"),
        rx.cond(State.has_file, _preview(), _dropzone()),
        spacing="3",
        align="stretch",
        height="100%",
        width="100%",
        padding="1rem",
    )
