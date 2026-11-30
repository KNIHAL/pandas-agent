"""Regression: LocalExecutor must work no matter what the caller's cwd is."""

from execution_backend import LocalExecutor
from execution_backend.contracts import ExecutionRequest


def test_execute_works_from_foreign_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    res = LocalExecutor().execute(ExecutionRequest(code="result = 1 + 1"))
    assert res.success, res.error_message
    assert res.result == 2


def test_worker_failure_surfaces_stderr(tmp_path, monkeypatch):
    # Break the worker import path so it crashes at startup; the error must
    # carry the worker's stderr instead of a bare "exited without a result".
    import execution_backend.local_executor as le

    monkeypatch.setattr(le, "_PACKAGE_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    res = LocalExecutor().execute(ExecutionRequest(code="result = 1"))
    assert not res.success
    assert "stderr" in (res.error_message or "").lower()
