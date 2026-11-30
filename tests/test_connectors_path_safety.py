"""Regression: file connectors must never read outside their root directory."""

import pandas as pd
import pytest

from connectors.csv_connector import CSVConnector
from connectors.errors import EntityNotFoundError
from connectors.excel_connector import ExcelConnector


@pytest.fixture
def sandbox(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    pd.DataFrame({"id": [1, 2]}).to_csv(root / "ok.csv", index=False)
    pd.DataFrame({"secret": ["x"]}).to_csv(tmp_path / "outside.csv", index=False)
    pd.DataFrame({"secret": ["x"]}).to_excel(tmp_path / "outside.xlsx", index=False)
    pd.DataFrame({"id": [1]}).to_excel(root / "ok.xlsx", index=False)
    return tmp_path, root


@pytest.mark.parametrize("make_bad", [
    lambda tmp, root: "../outside.csv",
    lambda tmp, root: "..\\outside.csv",
    lambda tmp, root: str(tmp / "outside.csv"),
    lambda tmp, root: "sub/../../outside.csv",
    lambda tmp, root: "",
    lambda tmp, root: "ok.csv\x00.txt",
])
def test_csv_rejects_escapes(sandbox, make_bad):
    tmp, root = sandbox
    conn = CSVConnector(root)
    bad = make_bad(tmp, root)
    with pytest.raises(EntityNotFoundError):
        conn.fetch(bad)
    with pytest.raises(EntityNotFoundError):
        conn.get_schema(bad)


def test_csv_rejects_non_csv_extension(sandbox):
    tmp, root = sandbox
    (root / "notes.txt").write_text("a,b\n1,2\n")
    with pytest.raises(EntityNotFoundError):
        CSVConnector(root).fetch("notes.txt")


def test_csv_still_reads_legit_file(sandbox):
    _, root = sandbox
    assert len(CSVConnector(root).fetch("ok.csv")) == 2


@pytest.mark.parametrize("make_bad", [
    lambda tmp, root: "../outside.xlsx",
    lambda tmp, root: "..\\outside.xlsx",
    lambda tmp, root: str(tmp / "outside.xlsx"),
    lambda tmp, root: "../outside.xlsx#Sheet1",
])
def test_excel_rejects_escapes(sandbox, make_bad):
    tmp, root = sandbox
    conn = ExcelConnector(root)
    bad = make_bad(tmp, root)
    with pytest.raises(EntityNotFoundError):
        conn.fetch(bad)
    with pytest.raises(EntityNotFoundError):
        conn.get_schema(bad)


def test_excel_still_reads_legit_file(sandbox):
    _, root = sandbox
    assert len(ExcelConnector(root).fetch("ok.xlsx")) == 1
