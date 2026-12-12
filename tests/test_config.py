"""Settings: database URLs from hosting providers are accepted."""
import pytest

from backend.config import Settings


@pytest.mark.parametrize("given", [
    "postgres://user:pw@host:5432/db",          # Render / Heroku style
    "postgresql://user:pw@host:5432/db",        # Render "internal URL"
    "postgresql+psycopg://user:pw@host:5432/db",
])
def test_provider_urls_use_the_psycopg_driver(given):
    assert Settings(database_url=given).database_url == "postgresql+psycopg://user:pw@host:5432/db"


def test_non_postgresql_url_is_rejected():
    with pytest.raises(ValueError):
        Settings(database_url="sqlite:///./opportunitymatch.db")
