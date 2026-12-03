"""The runtime wiring: a CSV folder -> fetch_dataset -> execute_code / drill_down / generate_chart,
all passing one dataset_id around (no data retyped), with file access confined to the folder."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import desktop_runtime.main as rt

client = TestClient(rt.app)


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(rt, "DATA_DIR_FILE", tmp_path / "data_dir.txt")
    data = tmp_path / "data"
    data.mkdir()
    (data / "sales.csv").write_text("region,product,revenue\nN,A,10\nN,B,20\nS,A,5\nS,B,40\nS,A,7\n")
    original = list(rt.RUNTIME.data_roots)
    resp = client.put("/data-folder", json={"path": str(data)})
    assert resp.status_code == 200, resp.text
    yield data
    if original:
        rt.attach_data_folder(rt.RUNTIME.datasets, rt.RUNTIME.data_roots, original[0])


def call(name, **args):
    res = rt.GATEWAY.invoke(name, args)
    assert res.success, res.error
    return res.data


def test_data_folder_endpoint_lists_csv_files(folder):
    body = client.get("/data-folder").json()
    assert body["csv_files"] == ["sales.csv"]
    assert Path(body["path"]) == folder.resolve()


def test_bad_data_folder_is_rejected(folder):
    assert client.put("/data-folder", json={"path": str(folder / "nope")}).status_code == 400


def test_one_dataset_id_flows_through_every_tool(folder):
    did = call("fetch_dataset", source="csv", entity="sales.csv").dataset_id

    ex = call("execute_code", code="result = df.groupby('region')['revenue'].sum().reset_index()", dataset_id=did)
    assert ex.dataset_id and ex.rows == 2 and ex.result is None  # DataFrame result became a handle

    chart = call("generate_chart", chart_type="bar", dataset_id=ex.dataset_id, x="region", y=["revenue"])
    html = Path(chart.html_path).read_text(encoding="utf-8")
    assert '"labels":["S","N"]' in html and "<script src" not in html
    Path(chart.html_path).unlink()
    Path(chart.html_path).with_suffix(".payload.json").unlink(missing_ok=True)

    inv = client.post("/investigations", json={"question": "which product drives revenue?"}).json()
    dd = call("drill_down", investigation_id=inv["id"], dataset_id=did, group_cols="product", metric_col="revenue")
    assert {r["product"]: r["revenue"] for r in dd.rows} == {"A": 22, "B": 60}


def test_execute_code_file_path_limited_to_the_data_folder(folder, tmp_path):
    inside = call("execute_code", code="result = int(pd.read_csv(file_path).shape[0])", file_path=str(folder / "sales.csv"))
    assert inside.success and inside.result == 5
    outside = tmp_path / "other.csv"
    outside.write_text("a\n1\n")
    blocked = call("execute_code", code="result = 1", file_path=str(outside))
    assert not blocked.success and blocked.error_type == "FILE_NOT_ALLOWED"


def test_changing_the_folder_moves_the_allowed_root(folder, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    (other / "x.csv").write_text("a\n1\n")
    assert client.put("/data-folder", json={"path": str(other)}).status_code == 200
    assert call("execute_code", code="result = 1", file_path=str(folder / "sales.csv")).error_type == "FILE_NOT_ALLOWED"
    assert call("execute_code", code="result = 1", file_path=str(other / "x.csv")).success


def test_chat_system_prompt_lists_the_loadable_files(folder):
    text = rt.build_chat_system()
    assert "sales.csv" in text and "fetch_dataset" in text and "dataset_id" in text


def test_charts_endpoint_serves_generated_charts_only(folder):
    did = call("fetch_dataset", source="csv", entity="sales.csv").dataset_id
    out = call("generate_chart", chart_type="bar", dataset_id=did, x="region", y=["revenue"])
    name = Path(out.html_path).name
    ok = client.get(f"/charts/{name}")
    assert ok.status_code == 200 and "text/html" in ok.headers["content-type"] and "Chart.js v4.4.7" in ok.text
    for bad in ["../main.py", "..%2Fmain.py", "sales.csv", "chart_bar_1_deadbeef.html", "chart_bar_1_zzzzzzzz.html"]:
        assert client.get(f"/charts/{bad}").status_code == 404
    Path(out.html_path).unlink()
    Path(out.html_path).with_suffix(".payload.json").unlink(missing_ok=True)
