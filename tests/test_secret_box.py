"""Encryption at rest for provider API keys and data-source credentials."""
from __future__ import annotations

import sys
import types

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import text

from settings import SettingsRepository, secret_box
from settings.db import make_engine, make_session_factory
from settings.secret_box import KEY_FILE_NAME, PREFIX, SecretBox, resolve_key


@pytest.fixture(autouse=True)
def restore_box_state():
    saved = (secret_box._key_dir, secret_box._box)
    yield
    secret_box._key_dir, secret_box._box = saved


class FakeKeyring(types.ModuleType):
    """Stands in for the `keyring` package so the real OS credential store is never touched."""

    def __init__(self, broken: bool = False) -> None:
        super().__init__("keyring")
        self.store: dict[tuple[str, str], str] = {}
        self.broken = broken

    def get_password(self, service, account):
        if self.broken:
            raise RuntimeError("no keyring backend")
        return self.store.get((service, account))

    def set_password(self, service, account, value):
        if self.broken:
            raise RuntimeError("no keyring backend")
        self.store[(service, account)] = value


@pytest.fixture()
def no_env_key(monkeypatch):
    monkeypatch.delenv("CAUSLY_SECRET_KEY", raising=False)


@pytest.fixture()
def fake_keyring(monkeypatch, no_env_key):
    keyring = FakeKeyring()
    monkeypatch.setitem(sys.modules, "keyring", keyring)
    return keyring


def raw(engine, sql: str):
    with engine.connect() as conn:
        return conn.execute(text(sql)).scalar()


# -- the box ------------------------------------------------------------------------------


def test_round_trip_and_stored_form():
    box = SecretBox(Fernet.generate_key())

    stored = box.encrypt("sk-secret-1234")

    assert stored.startswith(PREFIX)
    assert "sk-secret" not in stored
    assert box.decrypt(stored) == "sk-secret-1234"


def test_unicode_and_empty_values_round_trip():
    box = SecretBox(Fernet.generate_key())
    for value in ("", "pässwörd-日本語"):
        assert box.decrypt(box.encrypt(value)) == value


def test_encrypting_twice_gives_different_ciphertexts():
    box = SecretBox(Fernet.generate_key())
    assert box.encrypt("same") != box.encrypt("same")


def test_plaintext_from_before_encryption_reads_as_itself():
    assert SecretBox(Fernet.generate_key()).decrypt("sk-old-plaintext") == "sk-old-plaintext"


def test_a_value_encrypted_with_another_key_reads_as_empty_instead_of_crashing():
    stored = SecretBox(Fernet.generate_key()).encrypt("secret")
    assert SecretBox(Fernet.generate_key()).decrypt(stored) == ""


# -- where the key comes from ---------------------------------------------------------------


def test_env_key_wins_and_the_keyring_is_not_touched(monkeypatch, tmp_path, fake_keyring):
    key = Fernet.generate_key()
    monkeypatch.setenv("CAUSLY_SECRET_KEY", key.decode())

    assert resolve_key(tmp_path) == key
    assert fake_keyring.store == {}
    assert not (tmp_path / KEY_FILE_NAME).exists()


def test_an_invalid_env_key_fails_loudly(monkeypatch, tmp_path):
    monkeypatch.setenv("CAUSLY_SECRET_KEY", "not-a-key")

    with pytest.raises(ValueError, match="CAUSLY_SECRET_KEY"):
        resolve_key(tmp_path)


def test_the_os_credential_store_is_used_and_remembered(tmp_path, fake_keyring):
    first = resolve_key(tmp_path)
    second = resolve_key(tmp_path)

    assert first == second
    assert list(fake_keyring.store.values()) == [first.decode()]
    assert not (tmp_path / KEY_FILE_NAME).exists()


def test_an_existing_key_file_beats_the_keyring_so_old_data_stays_readable(tmp_path, fake_keyring):
    file_key = Fernet.generate_key()
    (tmp_path / KEY_FILE_NAME).write_bytes(file_key)
    fake_keyring.store[("causly-analyst", "settings-encryption-key")] = Fernet.generate_key().decode()

    assert resolve_key(tmp_path) == file_key


def test_without_a_working_keyring_a_key_file_is_created_and_reused(tmp_path, monkeypatch, no_env_key):
    monkeypatch.setitem(sys.modules, "keyring", FakeKeyring(broken=True))

    first = resolve_key(tmp_path)

    assert (tmp_path / KEY_FILE_NAME).read_bytes() == first
    assert resolve_key(tmp_path) == first


def test_in_memory_databases_get_a_throwaway_key(no_env_key):
    assert resolve_key(None) != resolve_key(None)


# -- the database ----------------------------------------------------------------------------


def test_provider_api_keys_are_encrypted_on_disk_but_normal_in_the_api():
    engine = make_engine(":memory:")
    repo = SettingsRepository(make_session_factory(engine))

    created = repo.create_provider(
        provider_name="groq", api_key="sk-secret-1234", model_name="m", display_label="Fast", is_default=True
    )

    stored = raw(engine, "SELECT api_key FROM providers")
    assert stored.startswith(PREFIX) and "sk-secret" not in stored
    assert created["api_key"].endswith("1234") and "sk-secret" not in created["api_key"]
    assert repo.get_provider(created["id"], reveal_key=True)["api_key"] == "sk-secret-1234"
    assert repo.get_default_provider(reveal_key=True)["api_key"] == "sk-secret-1234"


def test_editing_with_the_masked_key_still_keeps_the_real_one():
    repo = SettingsRepository(make_session_factory(make_engine(":memory:")))
    created = repo.create_provider(provider_name="groq", api_key="sk-secret-1234", model_name="m", display_label="A")

    repo.update_provider(created["id"], api_key=created["api_key"], display_label="B")

    updated = repo.get_provider(created["id"], reveal_key=True)
    assert (updated["api_key"], updated["display_label"]) == ("sk-secret-1234", "B")


def test_connection_params_are_encrypted_on_disk_and_round_trip_as_a_dict():
    engine = make_engine(":memory:")
    repo = SettingsRepository(make_session_factory(engine))

    repo.save_connection("postgres", {"connection_string": "postgresql://u:hunter2@h/db", "schema": "public"})

    stored = raw(engine, "SELECT params FROM connections")
    assert stored.startswith(PREFIX)
    assert "hunter2" not in stored and "public" not in stored
    assert repo.get_connection("postgres")["params"] == {
        "connection_string": "postgresql://u:hunter2@h/db",
        "schema": "public",
    }


def test_plaintext_saved_before_encryption_is_encrypted_once_at_startup(tmp_path):
    path = tmp_path / "settings.db"
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO providers (provider_name, api_key, model_name, display_label, is_default, created_at, updated_at) "
                "VALUES ('groq', 'sk-legacy-5678', 'm', 'Old', 1, '2026-01-01', '2026-01-01')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO connections (type, params, created_at, updated_at) "
                "VALUES ('stripe', '{\"secret_key\": \"sk_live_legacy\"}', '2026-01-01', '2026-01-01')"
            )
        )
    engine.dispose()

    reopened = make_engine(path)
    repo = SettingsRepository(make_session_factory(reopened))

    key_row = raw(reopened, "SELECT api_key FROM providers")
    params_row = raw(reopened, "SELECT params FROM connections")
    assert key_row.startswith(PREFIX) and "legacy" not in key_row
    assert params_row.startswith(PREFIX) and "sk_live_legacy" not in params_row
    assert repo.get_default_provider(reveal_key=True)["api_key"] == "sk-legacy-5678"
    assert repo.get_connection("stripe")["params"] == {"secret_key": "sk_live_legacy"}

    reopened.dispose()
    again = make_engine(path)
    assert raw(again, "SELECT api_key FROM providers") == key_row  # nothing re-encrypted


def test_losing_the_key_does_not_stop_the_app_from_reading_the_database(tmp_path, monkeypatch):
    path = tmp_path / "settings.db"
    repo = SettingsRepository(make_session_factory(make_engine(path)))
    repo.create_provider(provider_name="groq", api_key="sk-secret-1234", model_name="m", display_label="A")
    repo.save_connection("stripe", {"secret_key": "sk_live_x"})

    monkeypatch.setenv("CAUSLY_SECRET_KEY", Fernet.generate_key().decode())
    secret_box.configure(tmp_path)  # new key, as if the old one were gone

    assert repo.list_providers()[0]["api_key"] == ""
    assert repo.get_connection("stripe")["params"] == {}
