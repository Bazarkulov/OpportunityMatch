"""Test setup: tests run against PostgreSQL, in a separate schema called `pytest`.

The connection comes from TEST_DATABASE_URL, or else DATABASE_URL in .env. Because the tests use
their own schema, they never touch the app's real tables.
"""
import os

from sqlalchemy import create_engine, make_url, text

from backend.config import Settings, get_settings

TEST_SCHEMA = "pytest"

_url = make_url(os.environ.get("TEST_DATABASE_URL") or Settings().database_url)
with create_engine(_url).begin() as connection:
    connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {TEST_SCHEMA}"))
os.environ["DATABASE_URL"] = _url.update_query_dict({"options": f"-csearch_path={TEST_SCHEMA}"}).render_as_string(hide_password=False)
os.environ["AUTH_SECRET"] = "test-secret"
os.environ["CURATED_DATA_PATH"] = ""
get_settings.cache_clear()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.database import Base, create_tables, engine  # noqa: E402
from backend.main import app  # noqa: E402

create_tables()


@pytest.fixture(autouse=True)
def clean_database():
    """Empty every table before each test."""
    names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {names} CASCADE"))
    yield


@pytest.fixture
def client():
    with TestClient(app) as value:
        yield value
