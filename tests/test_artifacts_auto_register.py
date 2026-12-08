"""Charts, exports and reports are recorded as artifacts automatically."""
import os
from pathlib import Path

import pytest

from artifacts_visualization.db import make_engine, make_session_factory
from artifacts_visualization.gateway_adapter import make_artifacts_visualization_contracts
from artifacts_visualization.repository import ArtifactRepository
from tool_gateway.contracts import Permission
from tool_gateway.gateway import ToolGateway

ROWS = [
    {"product": "A", "revenue": 100},
    {"product": "B", "revenue": 200},
    {"product": "C", "revenue": 20},
]
COLUMNS = [
    {"name": "product", "type": "string", "examples": ["A", "B", "C"]},
    {"name": "revenue", "type": "number", "examples": [100, 200, 20]},
]


@pytest.fixture
def repo():
    return ArtifactRepository(make_session_factory(make_engine(":memory:")))


def make_gateway(repo, **kwargs):
    gw = ToolGateway(granted_permissions={Permission.ARTIFACT_WRITE, Permission.READ_DATA})
    for contract in make_artifacts_visualization_contracts(repo, **kwargs):
        gw.register(contract)
    return gw


@pytest.fixture
def gateway(repo):
    return make_gateway(repo)


@pytest.fixture
def created():
    """Collects generated files so each test cleans up after itself."""
    paths: list[str] = []
    yield paths
    for path in paths:
        for candidate in (Path(path), Path(path).with_suffix(".payload.json")):
            if candidate.exists():
                os.remove(candidate)


def chart(gateway, created, title="Revenue by Product"):
    result = gateway.invoke("generate_chart", {"chart_type": "bar", "columns": COLUMNS, "title": title})
    assert result.success, result.error
    created.append(result.data.html_path)
    return result.data


def test_generate_chart_registers_an_artifact(gateway, repo, created):
    out = chart(gateway, created)

    assert out.artifact_id is not None
    [record] = repo.list()
    assert record["id"] == out.artifact_id
    assert record["artifact_type"] == "chart"
    assert record["title"] == "Revenue by Product"
    assert record["file_path"] == out.html_path


def test_export_dataset_registers_an_artifact(gateway, repo, created):
    result = gateway.invoke("export_dataset", {"format": "csv", "data": ROWS, "title": "Revenue"})
    assert result.success, result.error
    created.append(result.data.file_path)

    [record] = repo.list()
    assert record["artifact_type"] == "csv"
    assert record["file_path"] == result.data.file_path
    assert result.data.artifact_id == record["id"]


def test_generate_report_registers_an_artifact(gateway, repo, created):
    result = gateway.invoke(
        "generate_report",
        {"title": "Q1 review", "sections": [{"heading": "Summary", "body": "Revenue grew."}]},
    )
    assert result.success, result.error
    created.append(result.data.file_path)

    [record] = repo.list()
    assert record["artifact_type"] == "report"
    assert result.data.artifact_id == record["id"]


def test_finalizing_an_already_registered_file_does_not_duplicate(gateway, repo, created):
    out = chart(gateway, created)

    result = gateway.invoke(
        "finalize_artifact",
        {
            "artifact_type": "chart",
            "title": "Renamed by the agent",
            "file_path": out.html_path,
            "generator_config": {"chart_type": "bar", "columns": COLUMNS},
        },
    )

    assert result.success, result.error
    assert result.data.id == out.artifact_id
    [record] = repo.list()
    assert record["title"] == "Renamed by the agent"


def test_regenerating_an_artifact_does_not_register_a_new_one(gateway, repo, created):
    out = chart(gateway, created)

    result = gateway.invoke("regenerate_artifact", {"artifact_id": out.artifact_id})

    assert result.success, result.error
    created.append(result.data.file_path)
    assert len(repo.list()) == 1


def test_each_new_chart_is_its_own_artifact(gateway, repo, created):
    first = chart(gateway, created, title="First")
    second = chart(gateway, created, title="Second")

    assert first.artifact_id != second.artifact_id
    assert {r["title"] for r in repo.list()} == {"First", "Second"}


def test_auto_finalize_can_be_turned_off(repo, created):
    out = chart(make_gateway(repo, auto_finalize=False), created)

    assert out.artifact_id is None
    assert repo.list() == []


def test_a_storage_failure_does_not_fail_the_tool(created):
    class BrokenRepo(ArtifactRepository):
        def __init__(self):
            pass

        def finalize(self, **kwargs):
            raise RuntimeError("disk full")

    out = chart(make_gateway(BrokenRepo()), created)

    assert out.artifact_id is None
    assert os.path.exists(out.html_path)
