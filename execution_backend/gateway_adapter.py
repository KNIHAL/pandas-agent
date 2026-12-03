"""Wraps an ExecutionBackend as a tool_gateway ToolContract.

Mirrors agent_core/gateway_adapter.py's role: the boundary between this
module's own request/result shape and tool-gateway's ToolContract/ToolResult
pipeline. Actual gateway.register(...) call is left to the wiring code
(server.py) that owns the ToolGateway instance.

Data flow (why the model never retypes or path-reads data):
  - `dataset_id` / `datasets` -> each dataset is loaded by the worker and shows
    up in the code as a DataFrame variable (`df`, or the names you give).
  - a DataFrame/Series `result` is stored as a NEW dataset and the tool returns
    its dataset_id + a short preview instead of every row, so the next tool
    (generate_chart, drill_down, another execute_code) takes that dataset_id.
  - `file_path` is only accepted inside `allowed_file_roots`.
"""

from __future__ import annotations

import keyword
import tempfile
from pathlib import Path
from typing import Callable, Sequence

import pandas as pd
from pydantic import BaseModel, Field

from tool_gateway.contracts import FailureBehavior, Permission, ToolContract

from .base import ExecutionBackend
from .contracts import ExecutionLimits, ExecutionRequest

PREVIEW_ROWS = 10


class ExecuteCodeInput(BaseModel):
    code: str = Field(
        description="Python, pandas is `pd`. Assign the final answer to `result`. "
        "A DataFrame/Series result is saved as a new dataset and returned as dataset_id."
    )
    dataset_id: str | None = Field(
        default=None, description="Load this dataset as DataFrame `df` (shortcut for datasets={'df': id})."
    )
    datasets: dict[str, str] | None = Field(
        default=None, description="{variable_name: dataset_id}; each is loaded as a DataFrame with that name."
    )
    file_path: str | None = Field(
        default=None, description="Optional file inside a registered data folder, readable as pd.read_*(file_path)."
    )


class ExecuteCodeOutput(BaseModel):
    success: bool
    result: object | None = None
    stdout: str = ""
    error_type: str | None = None
    error_message: str | None = None
    dataset_id: str | None = Field(default=None, description="Set when `result` was a DataFrame/Series.")
    rows: int | None = None
    columns: list[str] | None = None
    preview: list[dict] | None = None


def _under_any_root(file_path: str, roots: Sequence[Path]) -> bool:
    try:
        target = Path(file_path).resolve()
    except (OSError, ValueError):
        return False
    for root in roots:
        try:
            target.relative_to(Path(root).resolve())
            return True
        except (ValueError, OSError):
            continue
    return False


def _error(error_type: str, message: str) -> ExecuteCodeOutput:
    return ExecuteCodeOutput(success=False, error_type=error_type, error_message=message)


def make_execute_code_contract(
    backend: ExecutionBackend,
    timeout_seconds: float = 30.0,
    max_memory_mb: int = 512,
    *,
    dataset_resolver: Callable[[str], pd.DataFrame] | None = None,
    dataset_registrar: Callable[[pd.DataFrame], str] | None = None,
    allowed_file_roots: Sequence[Path | str] = (),
) -> ToolContract:
    """Build the 'execute_code' ToolContract for a given ExecutionBackend.

    dataset_resolver(dataset_id) -> DataFrame loads inputs; dataset_registrar(df)
    -> dataset_id stores a DataFrame result. Both are optional so the contract
    still works standalone (tests, no dataset registry): without a registrar a
    DataFrame result is returned inline as before.
    """
    # Keep the caller's sequence (not a copy): the runtime may change the data folder later.
    roots = allowed_file_roots

    def handler(inp: ExecuteCodeInput) -> ExecuteCodeOutput:
        if inp.file_path is not None and not _under_any_root(inp.file_path, roots):
            return _error(
                "FILE_NOT_ALLOWED",
                "file_path must be inside a registered data folder. Load data with fetch_dataset "
                "and pass dataset_id instead.",
            )

        names = dict(inp.datasets or {})
        if inp.dataset_id:
            names.setdefault("df", inp.dataset_id)
        for name in names:
            if not name.isidentifier() or keyword.iskeyword(name) or name in ("pd", "file_path", "result"):
                return _error("INVALID_INPUT", f"'{name}' is not a usable variable name for a dataset.")
        if names and dataset_resolver is None:
            return _error("INVALID_INPUT", "Loading datasets is not available in this runtime.")

        with tempfile.TemporaryDirectory(prefix="panda_ds_") as tmp:
            data_files: dict[str, str] = {}
            for name, dataset_id in names.items():
                try:
                    frame = dataset_resolver(dataset_id)  # type: ignore[misc]
                except Exception as e:  # noqa: BLE001 - surfaced to the model as a readable error
                    return _error("DATASET_NOT_FOUND", str(e))
                path = Path(tmp) / f"{name}.parquet"
                try:
                    frame.to_parquet(path)
                except Exception:  # noqa: BLE001 - e.g. mixed-type object columns parquet can't hold
                    path = Path(tmp) / f"{name}.csv"
                    frame.to_csv(path, index=False)
                data_files[name] = str(path)

            result = backend.execute(
                ExecutionRequest(
                    code=inp.code,
                    file_path=inp.file_path,
                    data_files=data_files,
                    limits=ExecutionLimits(timeout_seconds=timeout_seconds, max_memory_mb=max_memory_mb),
                )
            )

        out = ExecuteCodeOutput(
            success=result.success,
            result=result.result,
            stdout=result.stdout,
            error_type=result.error_type,
            error_message=result.error_message,
        )

        table = result.table
        if result.success and table and dataset_registrar is not None:
            frame = pd.DataFrame(table["records"], columns=table["columns"])
            out.dataset_id = dataset_registrar(frame)
            out.rows = table["rows"]
            out.columns = table["columns"]
            out.preview = table["records"][:PREVIEW_ROWS]
            out.result = None  # the rows live in the dataset now, not in the conversation
            if table.get("truncated"):
                note = f"[note] result had {table['rows']} rows; only the first {len(frame)} were saved."
                out.stdout = f"{out.stdout}\n{note}" if out.stdout else note
        return out

    return ToolContract(
        name="execute_code",
        purpose="Run pandas/numpy/matplotlib/duckdb/scipy code in a sandbox. Load data via dataset_id/datasets "
        "(DataFrame variables); a DataFrame result comes back as a new dataset_id.",
        input_schema=ExecuteCodeInput,
        output_schema=ExecuteCodeOutput,
        permission=Permission.EXECUTE_CODE,
        timeout_seconds=timeout_seconds + 5.0,
        failure_behavior=FailureBehavior.RETURN_ERROR,
        handler=handler,
    )
