"""Tests for the data-folder file endpoints (list, preview, upload) and desktop_runtime.data_files."""
from __future__ import annotations

import io

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from connectors.errors import EntityNotFoundError
from desktop_runtime import data_files
from desktop_runtime.main import RUNTIME, app, attach_data_folder

client = TestClient(app)


@pytest.fixture()
def data_dir(tmp_path):
    """Point the shared runtime at a temp folder for one test, then restore it."""
    previous = list(RUNTIME.data_roots)
    attach_data_folder(RUNTIME.datasets, RUNTIME.data_roots, tmp_path)
    yield tmp_path
    if previous:
        attach_data_folder(RUNTIME.datasets, RUNTIME.data_roots, previous[0])


def _make_files(folder):
    pd.DataFrame({"id": [1, 2, 3], "name": ["a", "b", None]}).to_csv(folder / "orders.csv", index=False)
    with pd.ExcelWriter(folder / "book.xlsx") as xw:
        pd.DataFrame({"x": [1, 2]}).to_excel(xw, sheet_name="First", index=False)
        pd.DataFrame({"y": [3, 4]}).to_excel(xw, sheet_name="Second", index=False)


# -- list ---------------------------------------------------------------------


def test_list_files_includes_csv_and_each_excel_sheet(data_dir):
    _make_files(data_dir)
    body = client.get("/data-folder/files").json()

    assert body["path"] == str(data_dir.resolve())
    by_entity = {f["entity"]: f for f in body["files"]}
    assert set(by_entity) == {"orders.csv", "book.xlsx#First", "book.xlsx#Second"}
    assert by_entity["orders.csv"]["kind"] == "csv"
    assert by_entity["orders.csv"]["size_bytes"] > 0
    assert by_entity["book.xlsx#Second"]["sheet"] == "Second"
    assert by_entity["book.xlsx#Second"]["name"] == "book.xlsx"


def test_list_files_empty_folder(data_dir):
    assert client.get("/data-folder/files").json()["files"] == []


# -- preview ------------------------------------------------------------------


def test_preview_csv_returns_rows_columns_and_nulls(data_dir):
    _make_files(data_dir)
    body = client.get("/data-folder/preview", params={"entity": "orders.csv"}).json()

    assert body["columns"] == ["id", "name"]
    assert body["dtypes"]["id"].startswith("int")
    assert body["rows"] == [
        {"id": 1, "name": "a"},
        {"id": 2, "name": "b"},
        {"id": 3, "name": None},
    ]


def test_preview_limit_is_applied(data_dir):
    _make_files(data_dir)
    body = client.get("/data-folder/preview", params={"entity": "orders.csv", "limit": 2}).json()
    assert len(body["rows"]) == 2


def test_preview_excel_sheet(data_dir):
    _make_files(data_dir)
    body = client.get("/data-folder/preview", params={"entity": "book.xlsx#Second"}).json()
    assert body["columns"] == ["y"]
    assert body["rows"] == [{"y": 3}, {"y": 4}]


@pytest.mark.parametrize(
    "entity",
    ["missing.csv", "../secret.csv", "book.xlsx#Nope", "orders.csv#Sheet1", "notes.txt"],
)
def test_preview_unknown_or_unsafe_entity_is_404(data_dir, entity):
    _make_files(data_dir)
    (data_dir / "notes.txt").write_text("hi")
    resp = client.get("/data-folder/preview", params={"entity": entity})
    assert resp.status_code == 404


def test_preview_unreadable_file_is_400(data_dir):
    (data_dir / "broken.xlsx").write_bytes(b"not an excel file")
    resp = client.get("/data-folder/preview", params={"entity": "broken.xlsx"})
    assert resp.status_code == 400
    assert "Could not read" in resp.json()["detail"]


# -- upload -------------------------------------------------------------------


def test_upload_csv_saves_file_and_returns_updated_list(data_dir):
    resp = client.put("/data-folder/files/sales.csv", content=b"a,b\n1,2\n3,4\n")

    assert resp.status_code == 200
    body = resp.json()
    assert body["saved"] == "sales.csv"
    assert [f["entity"] for f in body["files"]] == ["sales.csv"]
    assert (data_dir / "sales.csv").read_bytes() == b"a,b\n1,2\n3,4\n"


def test_upload_excel_file(data_dir):
    buf = io.BytesIO()
    pd.DataFrame({"x": [1]}).to_excel(buf, index=False)
    resp = client.put("/data-folder/files/new.xlsx", content=buf.getvalue())

    assert resp.status_code == 200
    assert "new.xlsx#Sheet1" in [f["entity"] for f in resp.json()["files"]]


def test_upload_existing_file_needs_overwrite(data_dir):
    client.put("/data-folder/files/a.csv", content=b"x\n1\n")

    assert client.put("/data-folder/files/a.csv", content=b"x\n2\n").status_code == 409
    assert (data_dir / "a.csv").read_bytes() == b"x\n1\n"

    resp = client.put("/data-folder/files/a.csv", params={"overwrite": "true"}, content=b"x\n2\n")
    assert resp.status_code == 200
    assert (data_dir / "a.csv").read_bytes() == b"x\n2\n"


@pytest.mark.parametrize("name", ["notes.txt", "script.py", "data"])
def test_upload_rejects_unsupported_extension(data_dir, name):
    assert client.put(f"/data-folder/files/{name}", content=b"x").status_code == 415


@pytest.mark.parametrize("name", [".hidden.csv", "bad:name.csv", "trailing.csv.", "a*b.csv"])
def test_upload_rejects_unsafe_names(data_dir, name):
    assert client.put(f"/data-folder/files/{name}", content=b"a\n1\n").status_code == 400


def test_upload_rejects_empty_body(data_dir):
    assert client.put("/data-folder/files/empty.csv", content=b"").status_code == 400
    assert not (data_dir / "empty.csv").exists()


def test_upload_rejects_unreadable_excel_and_leaves_no_file(data_dir):
    resp = client.put("/data-folder/files/bad.xlsx", content=b"definitely not excel")
    assert resp.status_code == 400
    assert not (data_dir / "bad.xlsx").exists()


def test_upload_enforces_size_cap(data_dir, monkeypatch):
    monkeypatch.setattr(data_files, "MAX_UPLOAD_BYTES", 10)
    resp = client.put("/data-folder/files/big.csv", content=b"a,b\n" + b"1,2\n" * 20)
    assert resp.status_code == 413
    assert not (data_dir / "big.csv").exists()


# -- module-level -------------------------------------------------------------


def test_preview_function_rejects_path_outside_root(tmp_path):
    with pytest.raises(EntityNotFoundError):
        data_files.preview(tmp_path, "../outside.csv")
