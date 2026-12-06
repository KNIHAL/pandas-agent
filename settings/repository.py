"""Query/write operations for the settings module.

build_resolved_system_prompt() is the important one: it's what desktop_
runtime./chat will call instead of taking `system` verbatim from the
frontend — it appends the current data-source-mapping list to whatever
custom instructions the user saved, so the agent always sees a fresh list
of what data sources exist and what they mean, without the user (or the
frontend) having to keep that text in sync by hand.
"""

from __future__ import annotations

from sqlalchemy.orm import Session, sessionmaker

from .errors import ConnectionNotFoundError, MappingNotFoundError, ProviderNotFoundError
from .models import Connection, DataSourceMapping, Provider, SystemPromptRow, _mask


class SettingsRepository:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    # -- providers ----------------------------------------------------------

    def list_providers(self) -> list[dict]:
        with self._session_factory() as session:
            rows = session.query(Provider).order_by(Provider.id).all()
            return [r.to_dict() for r in rows]

    def get_provider(self, provider_id: int, *, reveal_key: bool = False) -> dict:
        with self._session_factory() as session:
            row = session.get(Provider, provider_id)
            if row is None:
                raise ProviderNotFoundError(f"No provider with id {provider_id}.")
            return row.to_dict(reveal_key=reveal_key)

    def get_default_provider(self, *, reveal_key: bool = False) -> dict | None:
        with self._session_factory() as session:
            row = session.query(Provider).filter_by(is_default=True).one_or_none()
            return row.to_dict(reveal_key=reveal_key) if row else None

    def create_provider(
        self,
        *,
        provider_name: str,
        api_key: str,
        model_name: str,
        display_label: str,
        is_default: bool = False,
    ) -> dict:
        with self._session_factory() as session:
            if is_default:
                session.query(Provider).filter_by(is_default=True).update({"is_default": False})

            row = Provider(
                provider_name=provider_name,
                api_key=api_key,
                model_name=model_name,
                display_label=display_label,
                is_default=is_default,
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return row.to_dict()

    def update_provider(self, provider_id: int, **fields) -> dict:
        with self._session_factory() as session:
            row = session.get(Provider, provider_id)
            if row is None:
                raise ProviderNotFoundError(f"No provider with id {provider_id}.")

            if fields.get("is_default"):
                session.query(Provider).filter(Provider.id != provider_id).filter_by(is_default=True).update(
                    {"is_default": False}
                )

            # The UI only ever sees the masked key and sends it back on edit; storing that
            # would silently destroy the real key. Treat the masked echo as "unchanged".
            if fields.get("api_key") in (_mask(row.api_key), ""):
                fields.pop("api_key")

            for key, value in fields.items():
                if value is not None:
                    setattr(row, key, value)

            session.commit()
            session.refresh(row)
            return row.to_dict()

    def delete_provider(self, provider_id: int) -> None:
        with self._session_factory() as session:
            row = session.get(Provider, provider_id)
            if row is None:
                raise ProviderNotFoundError(f"No provider with id {provider_id}.")
            session.delete(row)
            session.commit()

    # -- system prompt --------------------------------------------------------

    def get_system_prompt(self) -> str:
        with self._session_factory() as session:
            row = session.get(SystemPromptRow, 1)
            return row.custom_instructions if row else ""

    def update_system_prompt(self, custom_instructions: str) -> str:
        with self._session_factory() as session:
            row = session.get(SystemPromptRow, 1)
            if row is None:
                row = SystemPromptRow(id=1, custom_instructions=custom_instructions)
                session.add(row)
            else:
                row.custom_instructions = custom_instructions
            session.commit()
            return custom_instructions

    def build_resolved_system_prompt(self) -> str:
        """custom_instructions + an auto-generated data-source reference block.

        Called fresh on every /chat request (not cached) so a connector
        added/removed/relabeled since the last message is reflected
        immediately, with no manual sync step for the user.
        """
        custom_instructions = self.get_system_prompt()
        mappings = self.list_data_source_mappings()

        if not mappings:
            return custom_instructions

        lines = [f"- {m['display_name']} ({m['source']}): {m['data_type_label']}" for m in mappings]
        data_source_block = "Available data sources:\n" + "\n".join(lines)

        if not custom_instructions:
            return data_source_block
        return f"{custom_instructions}\n\n{data_source_block}"

    # -- data source mapping ----------------------------------------------

    def list_data_source_mappings(self) -> list[dict]:
        with self._session_factory() as session:
            rows = session.query(DataSourceMapping).order_by(DataSourceMapping.id).all()
            return [r.to_dict() for r in rows]

    def get_data_source_mapping(self, mapping_id: int) -> dict:
        with self._session_factory() as session:
            row = session.get(DataSourceMapping, mapping_id)
            if row is None:
                raise MappingNotFoundError(f"No data source mapping with id {mapping_id}.")
            return row.to_dict()

    def create_data_source_mapping(
        self, *, source: str, display_name: str, data_type_label: str, description: str | None = None
    ) -> dict:
        with self._session_factory() as session:
            row = DataSourceMapping(
                source=source,
                display_name=display_name,
                data_type_label=data_type_label,
                description=description,
            )
            session.add(row)
            session.commit()
            session.refresh(row)
            return row.to_dict()

    def update_data_source_mapping(self, mapping_id: int, **fields) -> dict:
        with self._session_factory() as session:
            row = session.get(DataSourceMapping, mapping_id)
            if row is None:
                raise MappingNotFoundError(f"No data source mapping with id {mapping_id}.")
            for key, value in fields.items():
                if value is not None:
                    setattr(row, key, value)
            session.commit()
            session.refresh(row)
            return row.to_dict()

    def delete_data_source_mapping(self, mapping_id: int) -> None:
        with self._session_factory() as session:
            row = session.get(DataSourceMapping, mapping_id)
            if row is None:
                raise MappingNotFoundError(f"No data source mapping with id {mapping_id}.")
            session.delete(row)
            session.commit()

    # -- connections ------------------------------------------------------------

    def list_connections(self) -> list[dict]:
        """Saved connections with their raw params (secrets included): for the runtime, not the API."""
        with self._session_factory() as session:
            rows = session.query(Connection).order_by(Connection.id).all()
            return [{"type": r.type, "params": dict(r.params or {})} for r in rows]

    def get_connection(self, type_id: str) -> dict:
        with self._session_factory() as session:
            row = session.query(Connection).filter_by(type=type_id).one_or_none()
            if row is None:
                raise ConnectionNotFoundError(f"No saved connection of type '{type_id}'.")
            return {"type": row.type, "params": dict(row.params or {})}

    def save_connection(self, type_id: str, params: dict) -> dict:
        """Create or replace the connection of this type."""
        with self._session_factory() as session:
            row = session.query(Connection).filter_by(type=type_id).one_or_none()
            if row is None:
                row = Connection(type=type_id, params=params)
                session.add(row)
            else:
                row.params = params
            session.commit()
            return {"type": row.type, "params": dict(row.params or {})}

    def delete_connection(self, type_id: str) -> None:
        with self._session_factory() as session:
            row = session.query(Connection).filter_by(type=type_id).one_or_none()
            if row is None:
                raise ConnectionNotFoundError(f"No saved connection of type '{type_id}'.")
            session.delete(row)
            session.commit()
