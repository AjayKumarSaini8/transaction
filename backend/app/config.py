"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()


def normalize_database_url(raw_url: str | None) -> str:
    """Normalize DATABASE_URL for SQLAlchemy + psycopg3 or fall back to SQLite."""
    if not raw_url or not raw_url.strip():
        return "sqlite:///./local_dev.db"

    url = raw_url.strip()
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def parse_cors_origins(raw_origins: str | None) -> list[str]:
    """Parse comma-separated CORS origins from environment, stripping trailing slashes."""
    if not raw_origins or not raw_origins.strip():
        return ["http://localhost:5173", "http://127.0.0.1:5173"]
    origins = [
        origin.strip().rstrip("/") if origin.strip() != "*" else "*"
        for origin in raw_origins.split(",")
        if origin.strip()
    ]
    return origins or ["*"]


class Settings:
    """Runtime settings for the FastAPI application."""

    def __init__(self) -> None:
        self.database_url: str = normalize_database_url(os.getenv("DATABASE_URL"))
        self.cors_origins: list[str] = parse_cors_origins(os.getenv("CORS_ORIGINS"))
        self.app_title: str = "Transaction Import & Approval API"
        self.app_version: str = "1.0.0"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
