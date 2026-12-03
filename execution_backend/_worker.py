"""Subprocess entry point for LocalExecutor.

Invoked as: python -m execution_backend._worker <request.json> <result.json>

Runs in its own process so LocalExecutor can enforce wall-clock timeout and
memory limits from outside (kill the process) rather than trying to interrupt
exec() from within the same interpreter.
"""

from __future__ import annotations

import builtins
import io
import json
import sys

import pandas as pd

from .validator import CodeValidationError, validate

_SAFE_BUILTIN_NAMES = (
    "abs", "all", "any", "bool", "bytearray", "bytes", "dict", "enumerate",
    "filter", "float", "format", "frozenset", "int", "isinstance",
    "issubclass", "len", "list", "map", "max", "min", "next", "print",
    "range", "repr", "reversed", "round", "set", "slice", "sorted", "str",
    "sum", "tuple", "type", "zip",
    "True", "False", "None",
    "Exception", "ValueError", "TypeError", "KeyError", "IndexError",
    "StopIteration", "ZeroDivisionError", "RuntimeError", "ArithmeticError",
    "AttributeError", "NameError",
    # Needed internally for `import x` statements to work; direct source use
    # of the identifier '__import__' is separately blocked by validator.py.
    "__import__",
)

SAFE_BUILTINS = {name: getattr(builtins, name) for name in _SAFE_BUILTIN_NAMES if hasattr(builtins, name)}


def _serialize(value: object) -> object:
    if isinstance(value, (pd.DataFrame, pd.Series)):
        if hasattr(value, "memory_usage") and value.memory_usage(deep=True).sum() > 1e8:
            value = value.head(100)
        return value.to_dict()
    if isinstance(value, dict):
        return value
    try:
        json.dumps(value)
        return value
    except TypeError:
        return str(value)


MAX_TABLE_ROWS = 50_000
_BIG_RESULT_ROWS = 1000


def _as_frame(value: object) -> pd.DataFrame | None:
    """DataFrame/Series -> a flat DataFrame (labels in the index become columns)."""
    if isinstance(value, pd.Series):
        value = value.to_frame(name=value.name if value.name is not None else "value")
    if not isinstance(value, pd.DataFrame):
        return None
    df = value
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = ["_".join(str(p) for p in col) for col in df.columns]
    if not isinstance(df.index, pd.RangeIndex) or df.index.name is not None:
        df = df.reset_index()
    df.columns = [str(c) for c in df.columns]
    return df


def _table(df: pd.DataFrame) -> dict:
    return {
        "columns": list(df.columns),
        "records": df.head(MAX_TABLE_ROWS).to_dict("records"),
        "rows": len(df),
        "truncated": len(df) > MAX_TABLE_ROWS,
    }


def _lock_duckdb(frames: dict) -> None:
    """Make duckdb's default connection unable to touch the filesystem.

    Loaded DataFrames are registered as views first (replacement scans of
    Python variables stop working once external access is off), then external
    access is disabled and the configuration locked so user code cannot undo it.
    `duckdb.connect()` (a fresh, unlocked connection) is blocked by the validator.
    Fails closed: if locking fails, the run is aborted.
    """
    import duckdb

    getter = getattr(duckdb, "default_connection", None)
    con = getter() if callable(getter) else getter
    for name, frame in frames.items():
        con.register(name, frame)
    con.execute("SET enable_external_access=false")
    con.execute("SET lock_configuration=true")


def _write(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, default=str)


def main() -> None:
    request_path, result_path = sys.argv[1], sys.argv[2]
    with open(request_path, "r", encoding="utf-8") as f:
        request = json.load(f)

    code = request["code"]
    file_path = request.get("file_path")
    result = {"success": False, "result": None, "stdout": "", "error_type": None, "error_message": None}

    try:
        validate(code)
    except CodeValidationError as e:
        result["error_type"] = "SECURITY_VIOLATION"
        result["error_message"] = str(e)
        _write(result_path, result)
        return

    exec_globals: dict = {"__builtins__": SAFE_BUILTINS, "pd": pd, "file_path": file_path}
    stdout_capture = io.StringIO()
    old_stdout = sys.stdout
    sys.stdout = stdout_capture

    try:
        # Datasets are loaded here, by trusted worker code, never by user code.
        frames: dict = {}
        for name, path in (request.get("data_files") or {}).items():
            frames[name] = pd.read_parquet(path) if str(path).endswith(".parquet") else pd.read_csv(path)
        exec_globals.update(frames)
        if "duckdb" in code:
            _lock_duckdb(frames)

        exec(compile(code, "<user_code>", "exec"), exec_globals, exec_globals)
        value = exec_globals.get("result")
        if value is None:
            result["error_type"] = "NO_RESULT"
            result["error_message"] = "Code did not assign a 'result' variable."
        else:
            result["success"] = True
            frame = _as_frame(value)
            if frame is not None:
                result["table"] = _table(frame)
                # Don't ship a huge frame twice (table + to_dict); the table is the full copy.
                value = value.head(50) if len(frame) > _BIG_RESULT_ROWS else value
            result["result"] = _serialize(value)
    except Exception as e:  # noqa: BLE001 - worker boundary, must not crash unreported
        result["error_type"] = "EXECUTION_ERROR"
        result["error_message"] = str(e)
    finally:
        sys.stdout = old_stdout
        result["stdout"] = stdout_capture.getvalue()
        _write(result_path, result)


if __name__ == "__main__":
    main()
