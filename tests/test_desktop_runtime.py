"""Smoke tests for desktop_runtime: gateway wiring + HTTP surface.

Not a full agent-loop test (that needs a real/mocked LLMProvider) -- this
guards the thing most likely to silently break as modules evolve: that
build_gateway() still wires every module's contracts without error, and
that /health and /chat's request validation behave as the frontend expects.
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from desktop_runtime.main import GATEWAY, app

EXPECTED_TOOLS = {
    # data_catalog
    "list_sources", "inspect_source", "inspect_schema", "find_data",
    # connectors
    "query_data", "fetch_dataset", "materialize_dataset", "release_dataset",
    "profile_dataset", "check_missing", "check_duplicates", "check_invalid_values",
    "check_format_consistency", "check_date_coverage", "check_schema", "assess_data_quality",
    # execution_backend
    "execute_code",
    # investigation_engine
    "create_hypothesis", "test_hypothesis", "compare_segments", "drill_down",
    "evaluate_evidence", "verify_finding",
    # artifacts_visualization
    "generate_chart", "export_dataset", "generate_report", "finalize_artifact",
    "list_artifacts", "regenerate_artifact",
}

client = TestClient(app)


def test_gateway_registers_every_module_tool():
    assert set(GATEWAY.list_tools()) == EXPECTED_TOOLS


def test_health_endpoint_reports_tools():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert set(body["tools"]) == EXPECTED_TOOLS


def test_chat_rejects_unknown_provider():
    resp = client.post(
        "/chat",
        json={"provider": "not-a-real-provider", "api_key": "x", "message": "hi"},
    )
    # Pydantic's Literal validation rejects this before it reaches the handler.
    assert resp.status_code == 422


def test_chat_rejects_missing_message():
    resp = client.post("/chat", json={"provider": "claude", "api_key": "x"})
    assert resp.status_code == 422


def test_investigation_lifecycle():
    resp = client.post("/investigations", json={"question": "Why did signups drop in March?"})
    assert resp.status_code == 200
    state = resp.json()
    assert state["question"] == "Why did signups drop in March?"
    assert state["status"] == "active"

    resp2 = client.get(f"/investigations/{state['id']}")
    assert resp2.status_code == 200
    assert resp2.json()["id"] == state["id"]


def test_investigation_not_found():
    resp = client.get("/investigations/does-not-exist")
    assert resp.status_code == 404


def test_artifacts_list_starts_empty():
    resp = client.get("/artifacts")
    assert resp.status_code == 200
    assert isinstance(resp.json()["artifacts"], list)


def test_artifact_not_found():
    resp = client.get("/artifacts/999999")
    assert resp.status_code == 404
