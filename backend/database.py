"""Database engine, session management, and table creation."""
from __future__ import annotations

import os
from pathlib import Path

from sqlmodel import SQLModel, create_engine, Session

from backend.config import get_settings


def get_db_path() -> str:
    settings = get_settings()
    url = settings.database_url
    # Ensure data directory exists for SQLite
    if url.startswith("sqlite:///"):
        path = url.replace("sqlite:///", "")
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    return url


def create_db_engine():
    url = get_db_path()
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    return create_engine(url, echo=False, connect_args=connect_args)


engine = create_db_engine()


def init_db() -> None:
    """Create all tables."""
    # Import all models so SQLModel registers them
    from backend.models import (  # noqa: F401
        account, campaign, keyword, ad, asset, conversion, change_plan, snapshot
    )
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
