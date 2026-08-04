from __future__ import annotations

import os
from pathlib import Path
from typing import Optional, Union

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Base class for the application's database models."""


def resolve_database_path(db_path: Optional[Union[str, Path]] = None) -> Path:
    """Resolve the configured SQLite path and ensure its directory exists."""
    configured_path = db_path or os.getenv("DB_PATH", "./data/notes.db")
    path = Path(configured_path).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def create_database(db_path: Optional[Union[str, Path]] = None):
    path = resolve_database_path(db_path)
    engine = create_engine(
        f"sqlite:///{path}",
        connect_args={"check_same_thread": False},
    )
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return engine, session_factory


def session_dependency(session_factory: sessionmaker):
    """Build a FastAPI dependency that supplies and closes a database session."""

    def get_session():
        session: Session = session_factory()
        try:
            yield session
        finally:
            session.close()

    return get_session
