"""Saved data-source connections: catalog, validation, manager and HTTP API."""
from __future__ import annotations

import importlib
import inspect
import sys
import types

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from connectors.base import Connector
from connectors.registry import DatasetRegistry
from desktop_runtime import main
from desktop_runtime.connections import (
    CONNECTION_TYPES,
    MASK,
    ConnectionManager,
    ConnectionSetupError,
    ConnectionType,
    Field,
)
from settings import SettingsRepository
from settings.db import make_engine, make_session_factory

# -- the real catalog stays in step with the real connectors ---------------------


@pytest.mark.parametrize("ctype", CONNECTION_TYPES.values(), ids=lambda t: t.id)
def test_catalog_entry_matches_its_connector(ctype):
    try:
        cls = getattr(importlib.import_module(ctype.module), ctype.class_name)
    except ImportError as exc:
        pytest.skip(f"SDK for {ctype.id} not installed: {exc}")

    assert cls.name == ctype.id

    params = inspect.signature(cls.__init__).parameters
    accepted = {n for n in params if n != "self"}
    field_names = {f.name for f in ctype.fields}
    assert field_names <= accepted, f"fields the constructor does not accept: {field_names - accepted}"

    required_by_connector = {n for n, p in params.items() if n != "self" and p.default is inspect.Parameter.empty}
    required_by_form = {f.name for f in ctype.fields if f.required}
    assert required_by_connector <= required_by_form, (
        f"the form lets these be empty but the connector needs them: {required_by_connector - required_by_form}"
    )


def test_catalog_has_no_file_connectors():
    assert "csv" not in CONNECTION_TYPES and "excel" not in CONNECTION_TYPES


# -- a fake connector so the manager can be tested without any network -------------


class FakeConnector(Connector):
    name = "fakedb"
    instances: list["FakeConnector"] = []
    reachable = True
    explode_with: str | None = None

    def __init__(self, host: str, password: str, schema: str = "public") -> None:
        if FakeConnector.explode_with:
            raise RuntimeError(FakeConnector.explode_with.replace("{password}", password))
        self.host, self.password, self.schema = host, password, schema
        FakeConnector.instances.append(self)

    def test_connection(self) -> bool:
        return FakeConnector.reachable

    def list_entities(self) -> list[str]:
        return ["t"]

    def get_schema(self, entity: str) -> dict:
        return {"fields": [], "field_types": {}}

    def fetch(self, entity, *, columns=None, limit=None, filters=None) -> pd.DataFrame:
        return pd.DataFrame()


FAKE_TYPE = ConnectionType(
    "fakedb", "Fake DB", "A test database.", "fake_connector_mod", "FakeConnector",
    (
        Field("host", "Host"),
        Field("password", "Password", "secret"),
        Field("schema", "Schema", required=False, default="public"),
    ),
)


@pytest.fixture(autouse=True)
def fake_module(monkeypatch):
    module = types.ModuleType("fake_connector_mod")
    module.FakeConnector = FakeConnector
    monkeypatch.setitem(sys.modules, "fake_connector_mod", module)
    FakeConnector.instances = []
    FakeConnector.reachable = True
    FakeConnector.explode_with = None


@pytest.fixture()
def repo():
    return SettingsRepository(make_session_factory(make_engine(":memory:")))


@pytest.fixture()
def registry():
    return DatasetRegistry()


@pytest.fixture()
def manager(registry, repo):
    return ConnectionManager(registry, repo, {"fakedb": FAKE_TYPE})


# -- form validation ---------------------------------------------------------------


def test_clean_params_trims_applies_defaults_and_drops_unknown_keys():
    cleaned = FAKE_TYPE.clean_params({"host": "  db.local ", "password": " pw ", "junk": "x"}, {})
    assert cleaned == {"host": "db.local", "password": "pw", "schema": "public"}


def test_missing_required_field_is_named():
    with pytest.raises(ConnectionSetupError, match="'Host' is required"):
        FAKE_TYPE.clean_params({"password": "pw"}, {})


def test_secret_sent_back_empty_or_masked_keeps_the_stored_value():
    existing = {"host": "db.local", "password": "real-secret"}
    for sent in ("", MASK, None):
        cleaned = FAKE_TYPE.clean_params({"host": "db.local", "password": sent}, existing)
        assert cleaned["password"] == "real-secret"


def test_secret_is_required_when_nothing_is_stored():
    with pytest.raises(ConnectionSetupError, match="'Password' is required"):
        FAKE_TYPE.clean_params({"host": "h", "password": MASK}, {})


def test_path_field_must_be_an_existing_file(tmp_path):
    ctype = ConnectionType("p", "P", "d", "m", "C", (Field("key_file", "Key file", "path"),))
    good = tmp_path / "key.json"
    good.write_text("{}")

    assert ctype.clean_params({"key_file": str(good)}, {}) == {"key_file": str(good)}
    with pytest.raises(ConnectionSetupError, match="File not found"):
        ctype.clean_params({"key_file": str(tmp_path / "missing.json")}, {})


def test_select_field_only_accepts_listed_options():
    ctype = ConnectionType("s", "S", "d", "m", "C", (Field("env", "Environment", "select", options=("a", "b")),))

    assert ctype.clean_params({"env": "a"}, {}) == {"env": "a"}
    with pytest.raises(ConnectionSetupError, match="must be one of"):
        ctype.clean_params({"env": "c"}, {})


def test_mask_hides_secrets_but_not_other_fields():
    assert FAKE_TYPE.mask({"host": "db.local", "password": "real-secret", "schema": "public"}) == {
        "host": "db.local",
        "password": MASK,
        "schema": "public",
    }


# -- manager ------------------------------------------------------------------------


def test_save_connects_registers_and_stores(manager, registry, repo):
    entry = manager.save("fakedb", {"host": "db.local", "password": "real-secret"})

    assert registry.get_connector("fakedb").host == "db.local"
    assert repo.get_connection("fakedb")["params"]["password"] == "real-secret"
    assert entry["status"] == "connected"
    assert entry["params"]["password"] == MASK
    assert "real-secret" not in str(manager.list())


def test_nothing_is_saved_when_the_connection_does_not_work(manager, registry, repo):
    FakeConnector.reachable = False

    with pytest.raises(ConnectionSetupError, match="Could not connect to Fake DB"):
        manager.save("fakedb", {"host": "db.local", "password": "real-secret"})

    assert repo.list_connections() == []
    assert registry.list_sources() == []


def test_errors_from_the_connector_never_contain_the_secret(manager, repo):
    FakeConnector.explode_with = "bad URL for user:{password}@host"

    with pytest.raises(ConnectionSetupError) as info:
        manager.save("fakedb", {"host": "db.local", "password": "real-secret"})

    assert "real-secret" not in info.value.message
    assert MASK in info.value.message
    assert repo.list_connections() == []


def test_editing_with_a_masked_secret_keeps_and_uses_the_real_one(manager, repo):
    manager.save("fakedb", {"host": "db.local", "password": "real-secret"})

    manager.save("fakedb", {"host": "other.local", "password": MASK})

    assert repo.get_connection("fakedb")["params"] == {"host": "other.local", "password": "real-secret", "schema": "public"}
    assert FakeConnector.instances[-1].password == "real-secret"
    assert len(repo.list_connections()) == 1


def test_unknown_type_is_a_404(manager):
    with pytest.raises(ConnectionSetupError) as info:
        manager.save("nope", {})
    assert info.value.status_code == 404


def test_missing_sdk_is_reported_as_unavailable(registry, repo):
    missing = ConnectionType("x", "Thing", "d", "no_such_module_anywhere", "C", (Field("a", "A"),))
    mgr = ConnectionManager(registry, repo, {"x": missing})

    with pytest.raises(ConnectionSetupError, match="not available in this build") as info:
        mgr.save("x", {"a": "1"})

    assert info.value.status_code == 501


def test_remove_forgets_the_connection_everywhere(manager, registry, repo):
    manager.save("fakedb", {"host": "h", "password": "pw"})

    manager.remove("fakedb")

    assert repo.list_connections() == []
    assert registry.list_sources() == []
    assert manager.list() == []
    with pytest.raises(ConnectionSetupError) as info:
        manager.remove("fakedb")
    assert info.value.status_code == 404


def test_test_reports_ok_and_failures_and_updates_status(manager):
    manager.save("fakedb", {"host": "h", "password": "pw"})

    assert manager.test("fakedb") == {"ok": True, "message": None}

    FakeConnector.reachable = False
    result = manager.test("fakedb")
    assert result["ok"] is False
    assert "Could not connect" in result["message"]
    assert manager.list()[0]["status"] == "error"


def test_test_of_an_unsaved_connection_is_a_404(manager):
    with pytest.raises(ConnectionSetupError) as info:
        manager.test("fakedb")
    assert info.value.status_code == 404


def test_saved_connections_read_as_connecting_until_checked_then_load_saved_reconnects(registry, repo):
    repo.save_connection("fakedb", {"host": "h", "password": "pw"})
    mgr = ConnectionManager(registry, repo, {"fakedb": FAKE_TYPE})

    assert mgr.list()[0]["status"] == "connecting"
    assert registry.list_sources() == []

    mgr.load_saved()

    assert mgr.list()[0]["status"] == "connected"
    assert registry.list_sources() == ["fakedb"]


def test_load_saved_survives_one_broken_connection(registry, repo):
    other = ConnectionType("other", "Other", "d", "fake_connector_mod", "FakeConnector", (Field("host", "Host"), Field("password", "Password", "secret")))
    repo.save_connection("other", {"host": "h", "password": "pw"})
    repo.save_connection("fakedb", {"host": "h", "password": "pw"})
    mgr = ConnectionManager(registry, repo, {"other": other, "fakedb": FAKE_TYPE})
    FakeConnector.explode_with = "boom"

    mgr.load_saved()  # must not raise

    assert {c["status"] for c in mgr.list()} == {"error"}


def test_saved_connections_of_a_removed_type_are_ignored(registry, repo):
    repo.save_connection("retired", {"a": "1"})
    mgr = ConnectionManager(registry, repo, {"fakedb": FAKE_TYPE})

    assert mgr.list() == []
    mgr.load_saved()  # must not raise


# -- HTTP API -------------------------------------------------------------------------


@pytest.fixture()
def api(monkeypatch, registry, repo):
    monkeypatch.setattr(main.RUNTIME, "connections", ConnectionManager(registry, repo, {"fakedb": FAKE_TYPE}))
    return TestClient(main.app)


def test_api_lists_the_real_catalog():
    body = TestClient(main.app).get("/connections/types").json()

    ids = {t["id"] for t in body["types"]}
    assert {"postgres", "stripe", "snowflake"} <= ids
    postgres = next(t for t in body["types"] if t["id"] == "postgres")
    assert postgres["fields"][0]["kind"] == "secret"


def test_api_save_list_test_delete_round_trip(api):
    saved = api.put("/connections/fakedb", json={"params": {"host": "db.local", "password": "real-secret"}})
    assert saved.status_code == 200
    assert saved.json()["params"]["password"] == MASK

    listed = api.get("/connections").json()["connections"]
    assert [c["type"] for c in listed] == ["fakedb"]
    assert "real-secret" not in api.get("/connections").text

    assert api.post("/connections/fakedb/test").json() == {"ok": True, "message": None}

    assert api.delete("/connections/fakedb").status_code == 204
    assert api.get("/connections").json()["connections"] == []


def test_api_validation_errors_are_400_and_unknown_types_404(api):
    bad = api.put("/connections/fakedb", json={"params": {"host": "h"}})
    assert bad.status_code == 400
    assert "'Password' is required" in bad.json()["detail"]

    assert api.put("/connections/nope", json={"params": {}}).status_code == 404
    assert api.post("/connections/fakedb/test").status_code == 404
    assert api.delete("/connections/fakedb").status_code == 404


def test_api_failed_connection_is_400_with_a_message(api):
    FakeConnector.reachable = False

    resp = api.put("/connections/fakedb", json={"params": {"host": "h", "password": "pw"}})

    assert resp.status_code == 400
    assert "Could not connect" in resp.json()["detail"]
