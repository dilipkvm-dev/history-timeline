"""Database connection settings.

The database address is never written in code. It comes from the DATABASE_URL
environment variable (see .env.example for the format).
"""

import os
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session


def get_database_url() -> str:
    """Return DATABASE_URL, set up to use the psycopg (version 3) driver."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not set. Copy backend/.env.example to backend/.env "
            "and fill it in, or set the variable in your shell."
        )
    # Accept plain postgresql:// URLs too, and point them at psycopg 3.
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def make_engine() -> Engine:
    """Create a SQLAlchemy engine for the configured database."""
    return create_engine(get_database_url())


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """The app's shared engine, created the first time it is needed.

    Created lazily, so the app (and its /health check) can start without a database.
    """
    return make_engine()


def get_session() -> Iterator[Session]:
    """FastAPI dependency: a database session for one request."""
    with Session(get_engine()) as session:
        yield session
