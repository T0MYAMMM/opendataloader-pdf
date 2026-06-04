"""Reflex configuration for the OpenDataLoader-PDF Playground frontend.

Note: ``api_url`` here is *Reflex's own* event endpoint (the browser talks to the
Reflex backend over it). The FastAPI extraction service is a separate backend
that the Reflex state calls server-side via httpx — its URL is read from the
``PLAYGROUND_BACKEND_URL`` environment variable inside ``api_client.py``.
"""

import os

import reflex as rx

config = rx.Config(
    app_name="playground_ui",
    # Public URL of the Reflex backend (event server), reachable by the browser.
    api_url=os.getenv("REFLEX_API_URL", "http://localhost:8001"),
    backend_port=int(os.getenv("REFLEX_BACKEND_PORT", "8001")),
    frontend_port=int(os.getenv("REFLEX_FRONTEND_PORT", "3000")),
    telemetry_enabled=False,
    # Reflex 0.9 no longer generates `set_<field>` event handlers by default;
    # the sidebar binds directly to them, so opt back in.
    state_auto_setters=True,
)
