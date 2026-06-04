"""Application settings (pydantic-settings).

All values are overridable via environment variables (prefix ``PLAYGROUND_``),
which is how docker-compose injects per-environment configuration.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PLAYGROUND_",
        env_file=".env",
        extra="ignore",
    )

    app_name: str = "OpenDataLoader-PDF Playground API"
    log_level: str = "INFO"

    # Upload / safety limits.
    max_upload_bytes: int = 50 * 1024 * 1024  # 50 MB
    # Hard cap on a single extraction (seconds) so a pathological PDF can't pin
    # a worker forever. 0 disables the timeout.
    extraction_timeout_seconds: int = 300

    # Size of the thread pool that runs the blocking JVM subprocess.
    worker_threads: int = 4

    # CORS — the Reflex frontend origin(s). Comma-separated in env.
    cors_origins: list[str] = ["*"]

    @property
    def extraction_timeout(self) -> float | None:
        return float(self.extraction_timeout_seconds) if self.extraction_timeout_seconds else None


@lru_cache
def get_settings() -> Settings:
    """Cached singleton accessor used as a FastAPI dependency."""
    return Settings()
