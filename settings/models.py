"""ORM models for the settings module.

Three tables:
  - Provider: one row per configured LLM provider connection (multiple
    allowed — user can add Claude/Gemini/Groq, several models each, pick a
    default). is_default enforced at most-one via repository logic, not a
    DB constraint (SQLite doesn't do partial unique indexes cleanly here).
  - SystemPromptRow: single row (id fixed at 1) holding the user's custom
    instructions text. Kept as its own table (not a key-value blob) so it
    reads the same way the other two do.
  - DataSourceMapping: user-defined semantic label per connector `source`
    (matches connectors.Connector.name / data_catalog.source) — what the
    agent should understand this data source to mean (e.g. "revenue").
"""

from __future__ import annotations

import datetime as dt
import json

from sqlalchemy import Boolean, DateTime, String, Text, TypeDecorator
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .secret_box import get_box


class Base(DeclarativeBase):
    pass


class EncryptedText(TypeDecorator):
    """A string stored encrypted (see secret_box.py); reads and writes plain strings."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else get_box().encrypt(value)

    def process_result_value(self, value, dialect):
        return None if value is None else get_box().decrypt(value)


class EncryptedJSON(TypeDecorator):
    """A JSON-serialisable value stored encrypted; reads and writes plain dicts."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else get_box().encrypt(json.dumps(value))

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        text = get_box().decrypt(value)
        try:
            return json.loads(text) if text else {}
        except ValueError:
            return {}


class Provider(Base):
    __tablename__ = "providers"

    id: Mapped[int] = mapped_column(primary_key=True)

    provider_name: Mapped[str] = mapped_column(String(64))  # claude / gemini / groq
    api_key: Mapped[str] = mapped_column(EncryptedText)  # encrypted at rest
    model_name: Mapped[str] = mapped_column(String(128))
    display_label: Mapped[str] = mapped_column(String(128))  # user's own name, e.g. "Fast"
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.now(dt.UTC))
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime, default=lambda: dt.datetime.now(dt.UTC), onupdate=lambda: dt.datetime.now(dt.UTC)
    )

    def to_dict(self, *, reveal_key: bool = False) -> dict:
        return {
            "id": self.id,
            "provider_name": self.provider_name,
            "api_key": self.api_key if reveal_key else _mask(self.api_key),
            "model_name": self.model_name,
            "display_label": self.display_label,
            "is_default": self.is_default,
        }


class SystemPromptRow(Base):
    __tablename__ = "system_prompt"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    custom_instructions: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime, default=lambda: dt.datetime.now(dt.UTC), onupdate=lambda: dt.datetime.now(dt.UTC)
    )


class DataSourceMapping(Base):
    __tablename__ = "data_source_mapping"

    id: Mapped[int] = mapped_column(primary_key=True)

    source: Mapped[str] = mapped_column(String(128), unique=True, index=True)  # connector name
    display_name: Mapped[str] = mapped_column(String(128))
    data_type_label: Mapped[str] = mapped_column(String(128))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.now(dt.UTC))
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime, default=lambda: dt.datetime.now(dt.UTC), onupdate=lambda: dt.datetime.now(dt.UTC)
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source": self.source,
            "display_name": self.display_name,
            "data_type_label": self.data_type_label,
            "description": self.description,
        }


class Connection(Base):
    """A saved data-source connection: one per connector type (e.g. "postgres").

    `params` holds the connector's constructor arguments, secrets included, so it is
    protected exactly like the provider API keys above. The HTTP API never returns the
    secret values.
    """

    __tablename__ = "connections"

    id: Mapped[int] = mapped_column(primary_key=True)

    type: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # connector name
    params: Mapped[dict] = mapped_column(EncryptedJSON, default=dict)  # encrypted at rest

    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.now(dt.UTC))
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime, default=lambda: dt.datetime.now(dt.UTC), onupdate=lambda: dt.datetime.now(dt.UTC)
    )


def _mask(key: str) -> str:
    if not key:
        return ""
    return f"{'*' * max(len(key) - 4, 0)}{key[-4:]}"
