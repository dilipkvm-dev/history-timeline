"""Shared test setup for tests that need a real PostgreSQL + PostGIS database.

These tests use the database named in DATABASE_URL. They wipe it and rebuild it
from the migrations, so never point DATABASE_URL at a database you care about
while running them. If DATABASE_URL is not set, the database tests are skipped
(except in CI, where they fail instead, so they can never be skipped by accident).
"""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session

from app.db import make_engine

BACKEND_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    if not os.environ.get("DATABASE_URL"):
        if os.environ.get("CI"):
            pytest.fail("DATABASE_URL must be set in CI so the database tests run")
        pytest.skip("DATABASE_URL is not set, so database tests are skipped")
    return Config(str(BACKEND_DIR / "alembic.ini"))


@pytest.fixture(scope="session")
def migrated_engine(alembic_config):
    """Start from an empty schema, then run every migration."""
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    engine = make_engine()
    yield engine
    engine.dispose()


@pytest.fixture
def session(migrated_engine):
    """A database session whose changes are rolled back after each test."""
    with migrated_engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as s:
            yield s
        transaction.rollback()
