"""Tests for settings.repository — providers, system prompt, data source mapping."""

import pytest

from settings.db import make_engine, make_session_factory
from settings.errors import MappingNotFoundError, ProviderNotFoundError
from settings.repository import SettingsRepository


@pytest.fixture
def repo():
    engine = make_engine(":memory:")
    return SettingsRepository(make_session_factory(engine))


# -- providers ---------------------------------------------------------------


def test_create_and_list_providers(repo):
    repo.create_provider(provider_name="claude", api_key="sk-abc123", model_name="claude-sonnet", display_label="Smart")
    repo.create_provider(provider_name="groq", api_key="gsk-xyz789", model_name="llama-70b", display_label="Fast")
    providers = repo.list_providers()
    assert len(providers) == 2
    assert {p["display_label"] for p in providers} == {"Smart", "Fast"}


def test_api_key_is_masked_by_default(repo):
    created = repo.create_provider(
        provider_name="claude", api_key="sk-abc123", model_name="claude-sonnet", display_label="Smart"
    )
    fetched = repo.get_provider(created["id"])
    assert fetched["api_key"] != "sk-abc123"
    assert fetched["api_key"].endswith("3123") is False  # sanity: not literally unmasked
    assert fetched["api_key"].endswith("123")


def test_api_key_revealed_when_requested(repo):
    created = repo.create_provider(
        provider_name="claude", api_key="sk-abc123", model_name="claude-sonnet", display_label="Smart"
    )
    fetched = repo.get_provider(created["id"], reveal_key=True)
    assert fetched["api_key"] == "sk-abc123"


def test_only_one_default_provider_at_a_time(repo):
    first = repo.create_provider(
        provider_name="claude", api_key="k1", model_name="m1", display_label="A", is_default=True
    )
    second = repo.create_provider(
        provider_name="groq", api_key="k2", model_name="m2", display_label="B", is_default=True
    )
    providers = {p["id"]: p["is_default"] for p in repo.list_providers()}
    assert providers[first["id"]] is False
    assert providers[second["id"]] is True


def test_setting_default_via_update_unsets_previous(repo):
    first = repo.create_provider(
        provider_name="claude", api_key="k1", model_name="m1", display_label="A", is_default=True
    )
    second = repo.create_provider(provider_name="groq", api_key="k2", model_name="m2", display_label="B")

    repo.update_provider(second["id"], is_default=True)

    assert repo.get_provider(first["id"])["is_default"] is False
    assert repo.get_provider(second["id"])["is_default"] is True


def test_get_default_provider_returns_none_when_unset(repo):
    repo.create_provider(provider_name="claude", api_key="k1", model_name="m1", display_label="A")
    assert repo.get_default_provider() is None


def test_delete_provider(repo):
    created = repo.create_provider(provider_name="claude", api_key="k1", model_name="m1", display_label="A")
    repo.delete_provider(created["id"])
    assert repo.list_providers() == []


def test_get_unknown_provider_raises(repo):
    with pytest.raises(ProviderNotFoundError):
        repo.get_provider(999)


def test_delete_unknown_provider_raises(repo):
    with pytest.raises(ProviderNotFoundError):
        repo.delete_provider(999)


# -- system prompt -------------------------------------------------------


def test_system_prompt_defaults_empty(repo):
    assert repo.get_system_prompt() == ""


def test_update_and_get_system_prompt(repo):
    repo.update_system_prompt("Be terse and cite sources.")
    assert repo.get_system_prompt() == "Be terse and cite sources."


def test_update_system_prompt_twice_overwrites(repo):
    repo.update_system_prompt("first")
    repo.update_system_prompt("second")
    assert repo.get_system_prompt() == "second"


# -- data source mapping ---------------------------------------------------


def test_create_and_list_data_source_mappings(repo):
    repo.create_data_source_mapping(source="shopify", display_name="Shopify Store", data_type_label="revenue")
    repo.create_data_source_mapping(source="postgres_main", display_name="Main DB", data_type_label="churn")
    mappings = repo.list_data_source_mappings()
    assert {m["data_type_label"] for m in mappings} == {"revenue", "churn"}


def test_update_data_source_mapping(repo):
    created = repo.create_data_source_mapping(source="shopify", display_name="Shopify", data_type_label="revenue")
    updated = repo.update_data_source_mapping(created["id"], data_type_label="sales")
    assert updated["data_type_label"] == "sales"
    assert updated["source"] == "shopify"  # unchanged fields preserved


def test_delete_data_source_mapping(repo):
    created = repo.create_data_source_mapping(source="shopify", display_name="Shopify", data_type_label="revenue")
    repo.delete_data_source_mapping(created["id"])
    assert repo.list_data_source_mappings() == []


def test_unknown_mapping_raises(repo):
    with pytest.raises(MappingNotFoundError):
        repo.get_data_source_mapping(999)
    with pytest.raises(MappingNotFoundError):
        repo.update_data_source_mapping(999, display_name="x")
    with pytest.raises(MappingNotFoundError):
        repo.delete_data_source_mapping(999)


# -- resolved system prompt (the /chat integration point) -----------------


def test_resolved_prompt_is_just_custom_instructions_when_no_mappings(repo):
    repo.update_system_prompt("Be terse.")
    assert repo.build_resolved_system_prompt() == "Be terse."


def test_resolved_prompt_is_just_data_sources_when_no_custom_instructions(repo):
    repo.create_data_source_mapping(source="shopify", display_name="Shopify", data_type_label="revenue")
    resolved = repo.build_resolved_system_prompt()
    assert "Available data sources:" in resolved
    assert "Shopify" in resolved
    assert "revenue" in resolved


def test_resolved_prompt_combines_both(repo):
    repo.update_system_prompt("Be terse.")
    repo.create_data_source_mapping(source="shopify", display_name="Shopify", data_type_label="revenue")
    resolved = repo.build_resolved_system_prompt()
    assert resolved.startswith("Be terse.")
    assert "Available data sources:" in resolved
    assert "Shopify" in resolved


def test_resolved_prompt_reflects_mapping_changes_live(repo):
    repo.create_data_source_mapping(source="shopify", display_name="Shopify", data_type_label="revenue")
    first = repo.build_resolved_system_prompt()
    repo.create_data_source_mapping(source="postgres_main", display_name="Main DB", data_type_label="churn")
    second = repo.build_resolved_system_prompt()
    assert "postgres_main" not in first
    assert "postgres_main" in second


def test_editing_a_provider_with_the_masked_key_keeps_the_real_key():
    """The UI shows/sends back the masked key; saving that must not overwrite the real one."""
    from settings import SettingsRepository, make_engine, make_session_factory

    repo = SettingsRepository(make_session_factory(make_engine(":memory:")))
    p = repo.create_provider(provider_name="groq", api_key="gsk_realsecretkey1234",
                             model_name="m", display_label="L", is_default=True)
    repo.update_provider(p["id"], api_key=p["api_key"], model_name="m2")  # masked echo
    got = repo.get_provider(p["id"], reveal_key=True)
    assert got["api_key"] == "gsk_realsecretkey1234" and got["model_name"] == "m2"
    repo.update_provider(p["id"], api_key="gsk_newkey9999")  # a genuinely new key still saves
    assert repo.get_provider(p["id"], reveal_key=True)["api_key"] == "gsk_newkey9999"
