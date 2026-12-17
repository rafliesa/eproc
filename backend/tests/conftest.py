import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from app.api import access, ai, session, sources, tenders
from app.main import app
from app.modules.auth import LoginLimiter

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def database(monkeypatch):
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is required for PostgreSQL integration tests")
    parsed_url = make_url(url)
    if parsed_url.database != "eproc_test":
        pytest.fail("PostgreSQL integration tests require the eproc_test database")

    schema = f"test_{uuid4().hex}"
    admin = create_engine(parsed_url)
    engine = create_engine(
        parsed_url, connect_args={"options": f"-csearch_path={schema}"}
    )
    with admin.begin() as connection:
        connection.execute(CreateSchema(schema))

    try:
        config = Config(BACKEND / "alembic.ini")
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            command.check(config)
        for module in (access, ai, session, sources, tenders):
            monkeypatch.setattr(module, "get_engine", lambda: engine)
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        admin.dispose()


@pytest.fixture
def client():
    """Sign in without a password. Authentication has its own tests."""
    app.dependency_overrides[session.require_login] = lambda: None
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def anonymous(monkeypatch):
    monkeypatch.setattr(session, "limiter", LoginLimiter())
    monkeypatch.setenv("COOKIE_SECURE", "true")
    # Secure cookies need an HTTPS origin in the test client's cookie jar.
    with TestClient(app, base_url="https://testserver") as client:
        yield client
