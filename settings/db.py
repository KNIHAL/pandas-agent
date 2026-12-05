"""Engine/session setup for the settings module's SQLite store.

Default location: settings/settings.db, next to this module — same pattern
as data_catalog/catalog.db and artifacts_visualization's artifacts.db.
desktop_runtime overrides this with ~/.causly-analyst/settings.db at runtime.
Pass db_path=":memory:" for tests.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .models import Base

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "settings.db"


def make_engine(db_path: str | Path | None = None, *, echo: bool = False) -> Engine:
    if db_path == ":memory:":
        engine = create_engine(
            "sqlite:///:memory:",
            echo=echo,
            future=True,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    else:
        path = Path(db_path) if db_path else DEFAULT_DB_PATH
        engine = create_engine(f"sqlite:///{path}", echo=echo, future=True)
    Base.metadata.create_all(engine)
    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)
