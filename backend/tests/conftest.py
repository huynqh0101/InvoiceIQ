"""One disposable PostgreSQL schema per integration test, explicitly opt-in."""

import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.db import connect
from app.main import app


@pytest.fixture
def api(monkeypatch):
    if os.getenv("IQ_TEST_DB") != "1":
        pytest.skip("Set IQ_TEST_DB=1 to run PostgreSQL tests")
    for name in ("IQ_LLM_BASE_URL", "IQ_LLM_MODEL", "IQ_LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    for role in ("accountant", "reviewer"):
        monkeypatch.setenv(f"IQ_{role.upper()}_PASSWORD", f"demo-{role}")
    schema = "test_" + uuid4().hex
    with connect() as db:
        db.execute(f"CREATE SCHEMA {schema}")
    try:
        monkeypatch.setenv("PGOPTIONS", f"-c search_path={schema}")
        with connect() as db:
            assert (
                db.execute("SELECT current_schema() AS name").fetchone()["name"]
                == schema
            )
        command.upgrade(Config("alembic.ini"), "head")
        with TestClient(app) as client:
            yield client
    finally:
        with connect() as db:
            db.execute(f"DROP SCHEMA {schema} CASCADE")
