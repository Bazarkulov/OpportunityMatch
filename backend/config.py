"""Application settings, read from environment variables or the .env file."""
from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Public job boards that were checked to publish internships and other student roles.
DEFAULT_GREENHOUSE_BOARDS = (
    "figma,waymo,stripe,robinhood,databricks,coinbase,jumptrading,imc,point72,pinterest,"
    "lyft,airbnb,cloudflare,roblox,duolingo,datadog,asana,twitch,brex"
)
DEFAULT_LEVER_SITES = "palantir,zoox,xcimer,anybotics,hermeus"


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://opportunitymatch:opportunitymatch@localhost:5432/opportunitymatch"
    auth_secret: str = "development-only-change-me"
    access_token_minutes: int = 1440
    cors_origins: str = "http://localhost:3000"

    greenhouse_boards: str = DEFAULT_GREENHOUSE_BOARDS
    lever_sites: str = DEFAULT_LEVER_SITES
    curated_data_path: str = "data/curated_opportunities.json"
    collector_timeout_seconds: float = 20.0
    collection_admin_token: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("database_url")
    @classmethod
    def must_be_postgresql(cls, value: str) -> str:
        # Hosting providers (e.g. Render) give "postgres://" or "postgresql://" URLs; this project uses the psycopg 3 driver.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                value = "postgresql+psycopg://" + value[len(prefix):]
        if not value.startswith("postgresql"):
            raise ValueError("DATABASE_URL must be a PostgreSQL URL, e.g. postgresql+psycopg://user:password@localhost:5432/opportunitymatch")
        return value

    @staticmethod
    def csv(value: str) -> list[str]:
        """Split a comma-separated setting into a clean list."""
        return [item.strip() for item in value.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
