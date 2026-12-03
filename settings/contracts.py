"""Pydantic I/O schemas for the settings REST endpoints.

Not tool_gateway ToolContracts — settings is a desktop-app-only concern the
agent doesn't call directly (same reasoning desktop_runtime uses for
/investigations: a UI-level action, not an agent tool). These schemas back
plain FastAPI routes in desktop_runtime/main.py instead.
"""

from __future__ import annotations

from pydantic import BaseModel


class ProviderIn(BaseModel):
    provider_name: str
    api_key: str
    model_name: str
    display_label: str
    is_default: bool = False


class ProviderUpdate(BaseModel):
    provider_name: str | None = None
    api_key: str | None = None
    model_name: str | None = None
    display_label: str | None = None
    is_default: bool | None = None


class ProviderOut(BaseModel):
    id: int
    provider_name: str
    api_key: str  # masked unless explicitly revealed
    model_name: str
    display_label: str
    is_default: bool


class SystemPromptIn(BaseModel):
    custom_instructions: str


class SystemPromptOut(BaseModel):
    custom_instructions: str
    resolved_preview: str  # custom_instructions + auto-injected data source list


class DataSourceMappingIn(BaseModel):
    source: str
    display_name: str
    data_type_label: str
    description: str | None = None


class DataSourceMappingUpdate(BaseModel):
    display_name: str | None = None
    data_type_label: str | None = None
    description: str | None = None


class DataSourceMappingOut(BaseModel):
    id: int
    source: str
    display_name: str
    data_type_label: str
    description: str | None = None
