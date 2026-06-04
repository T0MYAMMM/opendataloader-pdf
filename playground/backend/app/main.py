"""FastAPI application factory.

Wires the routers, CORS, structured logging, and a catch-all exception handler
that renders our domain errors as ``ErrorResponse`` payloads.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import extraction, health
from app.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.domain.exceptions import PlaygroundError
from app.domain.models import ErrorResponse

logger = get_logger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Backend API for the OpenDataLoader-PDF Testing Playground.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(extraction.router, prefix="/api")

    @app.exception_handler(PlaygroundError)
    async def _domain_error_handler(_request: Request, exc: PlaygroundError) -> JSONResponse:
        """Render any uncaught domain error gracefully."""
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(
                error_type=exc.error_type,
                message=exc.message,
                detail=exc.detail,
            ).model_dump(),
        )

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {"service": settings.app_name, "docs": "/docs", "health": "/api/health"}

    logger.info("%s initialised", settings.app_name)
    return app


app = create_app()
