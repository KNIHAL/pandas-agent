"""Regression for a gap found after the first hardening pass: the sandbox could still read
arbitrary local files through pandas readers (e.g. pd.read_fwf) and duckdb. An earlier
test claimed this was blocked but failed for an unrelated reason (bad `sep`), so these
tests use real files and assert on the *reason* (validator / lock), not just failure."""

import pandas as pd
import pytest

from connectors.registry import DatasetRegistry
from execution_backend import CodeValidationError, LocalExecutor, make_execute_code_contract, validate
from tool_gateway.contracts import Permission
from tool_gateway.gateway import ToolGateway


@pytest.mark.parametrize("code", [
    "result = pd.read_csv('x.csv')",
    "result = pd.read_fwf('C:/Windows/win.ini')",
    "p = 'x.csv'\nresult = pd.read_csv(p)",
    "r = pd.read_csv\nresult = r('x.csv')",
    "from pandas import read_csv\nresult = 1",
    "from pandas import *\nresult = 1",
    "result = pd.read_sql('select 1', 'sqlite:///x.db')",
    "import numpy as np\nresult = np.loadtxt('x.txt')",
    "import numpy as np\nresult = np.genfromtxt('x.txt')",
    "import duckdb\ncon = duckdb.connect()\nresult = 1",
    "import duckdb\nresult = duckdb.read_csv('x.csv')",
    "import duckdb\nresult = duckdb.from_csv_auto('x.csv')",
])
def test_validator_blocks_file_reading_routes(code):
    with pytest.raises(CodeValidationError):
        validate(code)


@pytest.mark.parametrize("code", [
    "result = pd.read_csv(file_path)",
    "result = pd.read_parquet(file_path)",
    "result = pd.read_csv(filepath_or_buffer=file_path)",
    "import duckdb\nresult = duckdb.sql('select 1').fetchall()",
    "result = df.groupby('a').size()",
])
def test_validator_allows_the_sanctioned_forms(code):
    validate(code)


@pytest.fixture
def gw():
    registry = DatasetRegistry()
    gw = ToolGateway(granted_permissions={Permission.EXECUTE_CODE})
    gw.register(
        make_execute_code_contract(
            LocalExecutor(), dataset_resolver=lambda did: registry.get_dataset(did).df
        )
    )
    gw.registry = registry
    return gw


def run(gw, **args):
    res = gw.invoke("execute_code", args)
    assert res.success, res.error
    return res.data


def test_real_file_cannot_be_read_with_pandas(gw, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET-VALUE\n")
    out = run(gw, code=f"result = pd.read_fwf({str(secret)!r}).columns.tolist()")
    assert not out.success
    assert out.error_type == "SECURITY_VIOLATION"  # blocked by the validator, not by an accident
    assert "TOP-SECRET" not in str(out)


def _frame(gw):
    return gw.registry.register_dataframe(pd.DataFrame({"a": [1, 2, 3]}), source="t", entity="t").dataset_id


def test_duckdb_still_queries_loaded_datasets(gw):
    out = run(gw, code="import duckdb\nresult = duckdb.sql('select sum(a) s from df').fetchall()[0][0]", dataset_id=_frame(gw))
    assert out.success, out.error_message
    assert out.result == 6


def test_duckdb_cannot_read_a_real_file(gw, tmp_path):
    secret = tmp_path / "secret.csv"
    secret.write_text("v\nTOP-SECRET-VALUE\n")
    code = f"import duckdb\nresult = duckdb.sql(\"select * from read_csv('{secret.as_posix()}')\").fetchall()"
    out = run(gw, code=code)
    assert not out.success
    assert "TOP-SECRET" not in str(out)


def test_duckdb_cannot_write_a_file(gw, tmp_path):
    target = tmp_path / "out.csv"
    code = f"import duckdb\nduckdb.sql(\"copy (select 1 as x) to '{target.as_posix()}'\")\nresult = 1"
    out = run(gw, code=code)
    assert not out.success
    assert not target.exists()


def test_duckdb_lock_cannot_be_undone_from_user_code(gw, tmp_path):
    secret = tmp_path / "secret.csv"
    secret.write_text("v\nTOP-SECRET-VALUE\n")
    code = (
        "import duckdb\n"
        "duckdb.sql('set enable_external_access=true')\n"
        f"result = duckdb.sql(\"select * from read_csv('{secret.as_posix()}')\").fetchall()"
    )
    out = run(gw, code=code)
    assert not out.success
    assert "TOP-SECRET" not in str(out)
