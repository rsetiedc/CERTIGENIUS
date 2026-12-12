"""
Database helper for Streamlit.
Provides a cached SQLAlchemy engine and session factory.
"""
import os
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from config import Config


def _resolve_database_url():
    """Return a database URL.

    Uses SQLite by default (stored in the project directory) unless
    DATABASE_URL points at a hosted Postgres such as Neon. Neon hands out
    ``postgres://`` URLs in some places, which SQLAlchemy no longer accepts,
    so normalize it to ``postgresql://``.
    """
    url = (os.getenv("DATABASE_URL") or "sqlite:///certgen.db").strip()
    url = url.strip('"').strip("'")
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return url


def _engine_options(url):
    """Connection-pool options that work for both SQLite and Postgres."""
    options = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        # In-memory SQLite uses a single-connection pool that rejects these.
        if ":memory:" not in url:
            options.update(pool_size=2, max_overflow=3)
    else:
        options.update(
            pool_size=2,
            max_overflow=3,
            # Neon closes idle connections; recycle before that happens.
            pool_recycle=1800,
            connect_args={"connect_timeout": 10},
        )
    return options


@lru_cache(maxsize=1)
def init_connection():
    """Initialize and cache the database engine + tables.

    This runs once and reuses the engine across all reruns.
    Returns the SQLAlchemy engine.
    """
    url = _resolve_database_url()
    engine = create_engine(url, **_engine_options(url))

    # Ensure upload directories exist (for file-based storage)
    _ensure_directories()

    return engine


def _ensure_directories():
    """Create required directories if they don't exist."""
    for path in [
        os.path.join(os.getcwd(), Config.UPLOAD_FOLDER, "templates"),
        os.path.join(os.getcwd(), Config.UPLOAD_FOLDER, "participants"),
        os.path.join(os.getcwd(), Config.CERTIFICATE_FOLDER),
    ]:
        try:
            os.makedirs(path, exist_ok=True)
        except OSError:
            # Read-only filesystem (serverless deployments): uploaded files
            # and generated certificates are stored in the database instead.
            pass


def get_session():
    """Create a new database session from the cached engine."""
    engine = init_connection()
    Session = sessionmaker(bind=engine)
    return Session()
