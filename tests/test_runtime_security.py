"""CORS allowlist, Host check and the optional access token of the local runtime."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from desktop_runtime import main
from desktop_runtime.security import (
    DEFAULT_ORIGINS,
    TokenAuthMiddleware,
    allowed_hosts,
    allowed_origins,
    install_security,
)

EVIL = "https://evil.example"


def make_app(token: str | None) -> FastAPI:
    app = FastAPI()

    @app.get("/ping")
    def ping():
        return {"ok": True}

    @app.post("/ping")
    def ping_post():
        return {"ok": True}

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/stream")
    def stream():
        return StreamingResponse(iter(["a", "b"]), media_type="text/plain")

    install_security(app, token=token)
    return app


def client(token: str | None = None) -> TestClient:
    return TestClient(make_app(token))


# -- CORS ---------------------------------------------------------------------------


@pytest.mark.parametrize("origin", DEFAULT_ORIGINS)
def test_the_apps_own_origins_pass_cors(origin):
    resp = client().options(
        "/ping", headers={"Origin": origin, "Access-Control-Request-Method": "POST"}
    )
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == origin


def test_a_foreign_origin_is_refused_on_preflight():
    resp = client().options("/ping", headers={"Origin": EVIL, "Access-Control-Request-Method": "POST"})
    assert resp.status_code == 400
    assert "access-control-allow-origin" not in resp.headers


def test_a_foreign_origin_cannot_read_a_normal_response():
    resp = client().get("/ping", headers={"Origin": EVIL})
    assert "access-control-allow-origin" not in resp.headers


def test_extra_origins_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("CAUSLY_ALLOWED_ORIGINS", " https://one.example , https://two.example ")
    assert allowed_origins() == [*DEFAULT_ORIGINS, "https://one.example", "https://two.example"]


def test_the_real_app_no_longer_allows_every_origin():
    resp = TestClient(main.app).get("/health", headers={"Origin": EVIL})
    assert resp.status_code == 200
    assert "access-control-allow-origin" not in resp.headers


# -- Host header (DNS rebinding) ---------------------------------------------------------


@pytest.mark.parametrize("host", ["127.0.0.1:8765", "localhost:8765", "localhost"])
def test_loopback_hosts_are_accepted(host):
    assert client().get("/ping", headers={"Host": host}).status_code == 200


def test_other_hosts_are_rejected():
    resp = client().get("/ping", headers={"Host": "attacker.example:8765"})
    assert resp.status_code == 400


def test_extra_hosts_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("CAUSLY_ALLOWED_HOSTS", "box.lan")
    assert allowed_hosts() == ["127.0.0.1", "localhost", "box.lan"]


# -- access token ----------------------------------------------------------------------------


def test_without_a_configured_token_everything_is_open():
    assert client(None).get("/ping").status_code == 200


def test_requests_without_the_token_are_refused():
    resp = client("s3cret").get("/ping")
    assert resp.status_code == 401
    assert resp.headers["www-authenticate"] == "Bearer"


def test_wrong_token_is_refused():
    assert client("s3cret").get("/ping", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client("s3cret").get("/ping", headers={"Authorization": "Basic s3cret"}).status_code == 401


def test_bearer_token_is_accepted_for_any_method():
    c = client("s3cret")
    auth = {"Authorization": "Bearer s3cret"}
    assert c.get("/ping", headers=auth).status_code == 200
    assert c.post("/ping", headers=auth).status_code == 200


def test_query_token_works_for_get_only():
    c = client("s3cret")
    assert c.get("/ping", params={"token": "s3cret"}).status_code == 200
    assert c.post("/ping", params={"token": "s3cret"}).status_code == 401


def test_health_and_preflight_do_not_need_the_token():
    c = client("s3cret")
    assert c.get("/health").status_code == 200
    resp = c.options(
        "/ping",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    assert resp.status_code == 200


def test_a_refusal_still_carries_cors_headers_so_the_ui_can_read_it():
    resp = client("s3cret").get("/ping", headers={"Origin": "http://localhost:3000"})
    assert resp.status_code == 401
    assert resp.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_streaming_responses_pass_through_the_token_middleware():
    resp = client("s3cret").get("/stream", headers={"Authorization": "Bearer s3cret"})
    assert resp.status_code == 200
    assert resp.text == "ab"


def test_token_middleware_is_inert_without_a_token():
    inner = FastAPI()

    @inner.get("/x")
    def x():
        return {}

    wrapped = TokenAuthMiddleware(inner, token=None)
    assert TestClient(wrapped).get("/x").status_code == 200
