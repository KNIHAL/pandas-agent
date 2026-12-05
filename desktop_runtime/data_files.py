"""Listing, previewing and uploading the files in the data folder.

Pure functions and one small writer class, no FastAPI imports, so they can be
unit-tested on their own. The HTTP layer lives in desktop_runtime/main.py.

Scope: CSV (.csv) and Excel (.xlsx, .xls) files that sit directly in the data
folder, the same files the CSV and Excel connectors expose to the agent.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from connectors._paths import resolve_in_root
from connectors.errors import EntityNotFoundError

CSV_EXTS = (".csv",)
EXCEL_EXTS = (".xlsx", ".xls")
ALLOWED_EXTS = CSV_EXTS + EXCEL_EXTS

MAX_UPLOAD_BYTES = 500 * 1024 * 1024
MAX_PREVIEW_ROWS = 200
MAX_NAME_LENGTH = 200

_BAD_NAME_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


class UploadError(Exception):
    """A rejected upload. `status_code` is the HTTP status the API should answer with."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# -- listing ------------------------------------------------------------------


def _describe(root: Path, entity: str, kind: str) -> dict[str, Any]:
    file_part, _, sheet = entity.partition("#")
    size: int | None = None
    modified: str | None = None
    try:
        stat = (root / file_part).stat()
        size = stat.st_size
        modified = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
    except OSError:
        pass
    return {
        "name": file_part,
        "entity": entity,
        "kind": kind,
        "sheet": sheet or None,
        "size_bytes": size,
        "modified": modified,
    }


def describe_files(
    root: Path, csv_entities: list[str], excel_entities: list[str]
) -> list[dict[str, Any]]:
    """One entry per CSV file and one per Excel sheet, with size and modified time."""
    files = [_describe(root, e, "csv") for e in csv_entities]
    files += [_describe(root, e, "excel") for e in excel_entities]
    return files


# -- preview ------------------------------------------------------------------


def preview(root: Path, entity: str, limit: int = 20) -> dict[str, Any]:
    """First `limit` rows of a CSV file or Excel sheet (entity is `file.csv` or `file.xlsx#Sheet`).

    Reads only the rows it needs, so previewing a large file stays cheap.
    Raises EntityNotFoundError if the entity is not a supported file in `root`.
    """
    limit = max(1, min(int(limit), MAX_PREVIEW_ROWS))
    file_part, _, sheet = entity.partition("#")
    path = resolve_in_root(root, file_part)
    ext = path.suffix.lower() if path else ""

    if path is None or not path.is_file() or ext not in ALLOWED_EXTS:
        raise EntityNotFoundError(f"No CSV or Excel file '{file_part}' in the data folder.")

    if ext in CSV_EXTS:
        if sheet:
            raise EntityNotFoundError(f"'{file_part}' is a CSV file and has no sheets.")
        df = pd.read_csv(path, nrows=limit)
    else:
        try:
            df = pd.read_excel(path, sheet_name=sheet or 0, nrows=limit)
        except ValueError as exc:
            if sheet and "not found" in str(exc).lower():
                raise EntityNotFoundError(f"No sheet '{sheet}' in '{file_part}'.") from exc
            raise

    return {
        "entity": entity,
        "columns": [str(c) for c in df.columns],
        "dtypes": {str(c): str(t) for c, t in df.dtypes.items()},
        # to_json turns NaN/NaT into null and timestamps into ISO strings.
        "rows": json.loads(df.to_json(orient="records", date_format="iso")),
    }


# -- upload -------------------------------------------------------------------


def validate_upload_name(name: str) -> str:
    """A plain file name with a supported extension; no folders, no reserved characters."""
    if not name or name != name.strip():
        raise UploadError("File name is empty or has leading/trailing spaces.")
    if len(name) > MAX_NAME_LENGTH:
        raise UploadError(f"File name is longer than {MAX_NAME_LENGTH} characters.")
    if name.startswith(".") or name.endswith(".") or _BAD_NAME_CHARS.search(name):
        raise UploadError("File name contains characters that are not allowed.")
    if Path(name).suffix.lower() not in ALLOWED_EXTS:
        raise UploadError(
            f"Only {', '.join(ALLOWED_EXTS)} files can be uploaded.", status_code=415
        )
    return name


class UploadWriter:
    """Streams an upload into a temp file, then moves it into the data folder.

    The file only appears in the folder once it is complete and has been
    checked to be readable, so a dropped connection never leaves a partial file.
    Usage: write() each chunk, then commit(); call abort() on any failure.
    """

    def __init__(self, root: Path, name: str, *, overwrite: bool = False) -> None:
        self._name = validate_upload_name(name)
        self._root = root
        self._final = root / self._name
        if self._final.exists() and not overwrite:
            raise UploadError(f"'{self._name}' already exists in the data folder.", 409)
        fd, tmp = tempfile.mkstemp(suffix=Path(self._name).suffix.lower())
        self._tmp = Path(tmp)
        self._out = os.fdopen(fd, "wb")
        self._size = 0

    def write(self, chunk: bytes) -> None:
        self._size += len(chunk)
        if self._size > MAX_UPLOAD_BYTES:
            raise UploadError(
                f"File is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.", 413
            )
        self._out.write(chunk)

    def commit(self) -> Path:
        self._out.close()
        if self._size == 0:
            raise UploadError("The uploaded file is empty.")
        self._check_readable()
        shutil.move(str(self._tmp), str(self._final))
        return self._final

    def abort(self) -> None:
        try:
            self._out.close()
        finally:
            self._tmp.unlink(missing_ok=True)

    def _check_readable(self) -> None:
        try:
            if self._tmp.suffix in CSV_EXTS:
                pd.read_csv(self._tmp, nrows=5)
            else:
                pd.ExcelFile(self._tmp).close()
        except Exception as exc:
            kind = "CSV" if self._tmp.suffix in CSV_EXTS else "Excel"
            raise UploadError(f"'{self._name}' could not be read as a {kind} file: {exc}") from exc
