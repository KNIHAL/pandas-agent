"""Dataset handles: tools take/return a dataset_id instead of the model retyping rows
or reading file paths. Uses the real LocalExecutor subprocess + real ToolGateway."""

import pandas as pd
import pytest

from connectors.registry import DatasetRegistry
from execution_backend import LocalExecutor, make_execute_code_contract
from execution_backend.gateway_adapter import PREVIEW_ROWS
from investigation_engine.gateway_adapter import make_investigation_engine_contracts
from investigation_engine.loop_controller import InvestigationLoopController
from investigation_engine.persistence import InMemoryInvestigationStore
from investigation_engine.state import Bounds
from tool_gateway.contracts import Permission
from tool_gateway.gateway import ToolGateway


@pytest.fixture
def registry():
    return DatasetRegistry()


def _dataset(registry, df, entity="t"):
    return registry.register_dataframe(df, source="test", entity=entity).dataset_id


@pytest.fixture
def exec_gw(registry, tmp_path):
    gw = ToolGateway(granted_permissions={Permission.EXECUTE_CODE})
    gw.register(
        make_execute_code_contract(
            LocalExecutor(),
            dataset_resolver=lambda did: registry.get_dataset(did).df,
            dataset_registrar=lambda df: registry.register_dataframe(df, source="execute_code", entity="result").dataset_id,
            allowed_file_roots=[tmp_path / "data"],
        )
    )
    return gw


def run(gw, **args):
    res = gw.invoke("execute_code", args)
    assert res.success, res.error
    return res.data


# --- registry ---------------------------------------------------------------

def test_register_dataframe_creates_retrievable_dataset(registry):
    did = _dataset(registry, pd.DataFrame({"a": [1, 2]}))
    assert registry.get_dataset(did).df["a"].tolist() == [1, 2]


# --- execute_code: inputs ---------------------------------------------------

def test_dataset_id_is_loaded_as_df(exec_gw, registry):
    did = _dataset(registry, pd.DataFrame({"a": [1, 2, 3]}))
    out = run(exec_gw, code="result = int(df['a'].sum())", dataset_id=did)
    assert out.success and out.result == 6 and out.dataset_id is None


def test_named_datasets_can_be_joined(exec_gw, registry):
    o = _dataset(registry, pd.DataFrame({"id": [1, 2, 3], "cid": [10, 10, 20]}))
    c = _dataset(registry, pd.DataFrame({"cid": [10, 20], "state": ["SP", "RJ"]}))
    out = run(exec_gw, code="result = int(len(orders.merge(cust, on='cid')))", datasets={"orders": o, "cust": c})
    assert out.success and out.result == 3


def test_unknown_dataset_id_is_a_readable_error(exec_gw):
    out = run(exec_gw, code="result = 1", dataset_id="nope")
    assert not out.success and out.error_type == "DATASET_NOT_FOUND" and "nope" in out.error_message


def test_bad_variable_name_is_rejected(exec_gw, registry):
    did = _dataset(registry, pd.DataFrame({"a": [1]}))
    out = run(exec_gw, code="result = 1", datasets={"not valid": did})
    assert not out.success and out.error_type == "INVALID_INPUT"


# --- execute_code: DataFrame results become datasets ------------------------

def test_dataframe_result_becomes_a_dataset_not_rows(exec_gw, registry):
    did = _dataset(registry, pd.DataFrame({"k": ["x", "y", "x"], "v": [1, 2, 3]}))
    out = run(exec_gw, code="result = df.groupby('k')['v'].sum().reset_index()", dataset_id=did)
    assert out.success and out.dataset_id and out.result is None
    assert out.rows == 2 and out.columns == ["k", "v"]
    saved = registry.get_dataset(out.dataset_id).df
    assert saved.sort_values("k")["v"].tolist() == [4, 2]


def test_series_result_keeps_its_index_labels(exec_gw, registry):
    did = _dataset(registry, pd.DataFrame({"k": ["x", "y", "x"], "v": [1, 2, 3]}))
    out = run(exec_gw, code="result = df.groupby('k')['v'].sum()", dataset_id=did)
    assert out.columns == ["k", "v"]
    assert registry.get_dataset(out.dataset_id).df.shape == (2, 2)


def test_preview_is_bounded(exec_gw, registry):
    did = _dataset(registry, pd.DataFrame({"a": range(100)}))
    out = run(exec_gw, code="result = df", dataset_id=did)
    assert out.rows == 100 and len(out.preview) == PREVIEW_ROWS


def test_oversized_result_is_truncated_with_a_note(exec_gw, registry):
    out = run(exec_gw, code="result = pd.DataFrame({'x': range(60000)})")
    assert out.rows == 60000
    assert len(registry.get_dataset(out.dataset_id).df) == 50000
    assert "only the first 50000" in out.stdout


def test_scalar_results_are_unchanged(exec_gw):
    out = run(exec_gw, code="result = {'a': 1}")
    assert out.result == {"a": 1} and out.dataset_id is None


def test_without_a_registrar_dataframes_come_back_inline():
    gw = ToolGateway(granted_permissions={Permission.EXECUTE_CODE})
    gw.register(make_execute_code_contract(LocalExecutor()))
    out = run(gw, code="result = pd.DataFrame({'a': [1, 2]})")
    assert out.dataset_id is None and out.result == {"a": {"0": 1, "1": 2}}


# --- execute_code: file_path is confined to allowed roots -------------------

def test_file_path_outside_allowed_roots_is_refused(exec_gw, tmp_path):
    secret = tmp_path / "secret.csv"
    secret.write_text("a\n1\n")
    out = run(exec_gw, code="result = pd.read_csv(file_path).shape[0]", file_path=str(secret))
    assert not out.success and out.error_type == "FILE_NOT_ALLOWED"


def test_file_path_inside_allowed_root_works(exec_gw, tmp_path):
    (tmp_path / "data").mkdir()
    ok = tmp_path / "data" / "ok.csv"
    ok.write_text("a\n1\n2\n")
    out = run(exec_gw, code="result = int(pd.read_csv(file_path).shape[0])", file_path=str(ok))
    assert out.success and out.result == 2


def test_dotdot_cannot_escape_the_root(exec_gw, tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "secret.csv").write_text("a\n1\n")
    out = run(exec_gw, code="result = 1", file_path=str(tmp_path / "data" / ".." / "secret.csv"))
    assert out.error_type == "FILE_NOT_ALLOWED"


# --- investigation tools ----------------------------------------------------

@pytest.fixture
def inv(registry):
    store = InMemoryInvestigationStore()
    state = InvestigationLoopController(store=store).start("why?", bounds=Bounds(min_evidence_items=1))
    gw = ToolGateway(granted_permissions={Permission.READ_DATA, Permission.WRITE_DATA})
    for c in make_investigation_engine_contracts(store, dataset_resolver=lambda did: registry.get_dataset(did).df):
        gw.register(c)
    return gw, state.id


def test_drill_down_from_dataset_id(inv, registry):
    gw, iid = inv
    did = _dataset(registry, pd.DataFrame({"p": ["A", "A", "B"], "rev": [1, 2, 10]}))
    res = gw.invoke("drill_down", {"investigation_id": iid, "dataset_id": did, "group_cols": "p", "metric_col": "rev"})
    assert res.success
    assert {r["p"]: r["rev"] for r in res.data.rows} == {"A": 3, "B": 10}


def test_compare_segments_from_dataset_id(inv, registry):
    gw, iid = inv
    did = _dataset(registry, pd.DataFrame({"s": ["SP", "SP", "RJ"], "m": [5.0, 5.0, 4.0]}))
    res = gw.invoke("compare_segments", {
        "investigation_id": iid, "dataset_id": did, "segment_col": "s", "metric_col": "m",
        "segment_a": "SP", "segment_b": "RJ",
    })
    assert res.success and res.data.values == {"SP": 10.0, "RJ": 4.0}


def test_inline_data_still_works(inv):
    gw, iid = inv
    res = gw.invoke("drill_down", {
        "investigation_id": iid, "data": [{"p": "A", "rev": 1}], "group_cols": "p", "metric_col": "rev",
    })
    assert res.success


@pytest.mark.parametrize("extra", [{}, {"dataset_id": "x", "data": [{"p": "A", "rev": 1}]}])
def test_exactly_one_data_source_is_required(inv, extra):
    gw, iid = inv
    res = gw.invoke("drill_down", {"investigation_id": iid, "group_cols": "p", "metric_col": "rev", **extra})
    assert not res.success and res.error.type == "INVALID_INPUT"


def test_unknown_dataset_id_fails_cleanly(inv):
    gw, iid = inv
    res = gw.invoke("drill_down", {"investigation_id": iid, "dataset_id": "nope", "group_cols": "p", "metric_col": "rev"})
    assert not res.success


def test_dataset_id_without_resolver_is_a_clear_error():
    store = InMemoryInvestigationStore()
    state = InvestigationLoopController(store=store).start("why?", bounds=Bounds(min_evidence_items=1))
    gw = ToolGateway(granted_permissions={Permission.READ_DATA, Permission.WRITE_DATA})
    for c in make_investigation_engine_contracts(store):
        gw.register(c)
    res = gw.invoke("drill_down", {"investigation_id": state.id, "dataset_id": "x", "group_cols": "p", "metric_col": "rev"})
    assert not res.success and "dataset_id" in str(res.error)
