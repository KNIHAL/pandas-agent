"""AST-based static validator for code handed to LocalExecutor.

Runs BEFORE exec(), as a pre-check layered on top of the restricted
builtins used at exec time (defense-in-depth, not a hardened sandbox —
see LocalExecutor's docstring).
"""

from __future__ import annotations

import ast

ALLOWED_MODULES: set[str] = {
    "pandas", "numpy", "matplotlib", "matplotlib.pyplot", "duckdb",
    "scipy", "scipy.stats",
    "math", "statistics", "datetime", "json", "re", "collections", "itertools",
}

# Identifiers that must never appear as a bare name in user code, even though
# some of them (e.g. __import__) must remain reachable to the interpreter
# internally for normal `import` statements to keep working.
BLOCKED_NAMES: set[str] = {
    "eval", "exec", "compile", "__import__", "open", "input",
    "globals", "locals", "vars", "getattr", "setattr", "delattr",
    "breakpoint", "exit", "quit", "help",
}


# Attribute names that give a route out of the sandbox even though only
# `pd` (and allowlisted imports) are reachable: module reach-through
# (e.g. pd.io.common.os), process/file/pickle primitives, and file writers.
BLOCKED_ATTRS: set[str] = {
    "os", "sys", "io", "subprocess", "builtins", "importlib", "ctypes", "shutil",
    "socket", "urllib", "pathlib", "system", "popen", "environ", "modules",
    "eval", "read_pickle", "to_pickle", "read_clipboard", "to_clipboard",
    "to_excel", "to_parquet", "to_feather", "to_hdf", "to_sql", "to_orc", "to_stata",
    "savefig", "tofile", "fromfile", "save", "savez", "savez_compressed", "savetxt",
    "load", "write_text", "write_bytes",
    # More ways to read files / get an unrestricted handle:
    "loadtxt", "genfromtxt", "fromregex", "memmap", "npyio",
    # A fresh duckdb connection is not covered by the filesystem lock the worker
    # puts on duckdb's default connection (duckdb.sql / duckdb.query use that one).
    "connect", "from_csv_auto", "from_parquet",
}

# Any `.read_*` (pandas readers, duckdb.read_csv, ...) may only be called on the
# `file_path` variable, which the adapter restricts to registered data folders.
# Loaded datasets arrive as DataFrame variables, so user code never needs a path.
_READ_PREFIX = "read_"
_ALLOWED_READ_ARG = "file_path"

# Writers that return a string when called without a destination; only a
# call that names a path/buffer is a file write.
CONDITIONAL_WRITERS: set[str] = {"to_csv", "to_json", "to_html", "to_markdown", "to_latex", "to_xml"}
_DESTINATION_KWARGS: set[str] = {"path_or_buf", "path", "buf", "fname", "excel_writer"}


class CodeValidationError(Exception):
    def __init__(self, message: str, line: int | None = None) -> None:
        super().__init__(message)
        self.line = line


def validate(code: str) -> None:
    """Parse and statically validate code. Raises CodeValidationError if unsafe."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise CodeValidationError(f"Syntax error: {e}", line=e.lineno) from e

    # `.read_*` attributes that are being called (checked below); any other use
    # (aliasing `r = pd.read_csv`) is rejected so the call check can't be bypassed.
    called_readers: set[int] = {
        id(n.func) for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr.startswith(_READ_PREFIX)
    }

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                _check_module(alias.name, node.lineno)
        elif isinstance(node, ast.ImportFrom):
            _check_module(node.module or "", node.lineno)
            for alias in node.names:
                if alias.name.startswith(_READ_PREFIX) or alias.name in BLOCKED_ATTRS or alias.name == "*":
                    raise CodeValidationError(
                        f"Importing '{alias.name}' is not allowed.", line=node.lineno
                    )
        elif isinstance(node, ast.Name):
            if node.id in BLOCKED_NAMES:
                raise CodeValidationError(f"Use of '{node.id}' is not allowed.", line=node.lineno)
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__") and node.attr.endswith("__"):
                raise CodeValidationError(
                    f"Access to dunder attribute '{node.attr}' is not allowed.", line=node.lineno
                )
            if node.attr in BLOCKED_ATTRS:
                raise CodeValidationError(f"Access to '.{node.attr}' is not allowed.", line=node.lineno)
            if node.attr.startswith(_READ_PREFIX) and id(node) not in called_readers:
                raise CodeValidationError(
                    f"'.{node.attr}' may only be called directly on `{_ALLOWED_READ_ARG}`.", line=node.lineno
                )
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr.startswith(_READ_PREFIX):
                first = node.args[0] if node.args else None
                ok = (
                    len(node.args) >= 1
                    and isinstance(first, ast.Name)
                    and first.id == _ALLOWED_READ_ARG
                ) or (
                    not node.args
                    and any(
                        isinstance(kw.value, ast.Name) and kw.value.id == _ALLOWED_READ_ARG
                        for kw in node.keywords
                        if kw.arg in ("filepath_or_buffer", "path", "io", "path_or_buf", "path_or_buffer")
                    )
                )
                if not ok:
                    raise CodeValidationError(
                        f"'.{func.attr}' may only read `{_ALLOWED_READ_ARG}`. Load data with fetch_dataset and "
                        "pass dataset_id; the dataset is available as a DataFrame variable.",
                        line=node.lineno,
                    )
            if isinstance(func, ast.Attribute) and func.attr in CONDITIONAL_WRITERS:
                names_destination = bool(node.args) or any(
                    kw.arg is None or kw.arg in _DESTINATION_KWARGS for kw in node.keywords
                )
                if names_destination:
                    raise CodeValidationError(
                        f"'.{func.attr}' with a destination (file write) is not allowed.", line=node.lineno
                    )


def _check_module(name: str, lineno: int) -> None:
    top = name.split(".")[0]
    if name not in ALLOWED_MODULES and top not in ALLOWED_MODULES:
        raise CodeValidationError(f"Import of '{name}' is not allowed.", line=lineno)
