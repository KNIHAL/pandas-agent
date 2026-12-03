"""Turn a chart spec (+ a DataFrame) into the prepared payload the HTML template draws.

The model only names columns (`x`, `y`, `agg`, ...); aggregation, sorting and binning
happen here, so it never has to retype data into the tool call.

Payload shape (JSON-serialisable):
    {"type": "bar", "labels": [...], "series": [{"name": str, "data": [...]}],
     "xTitle": str, "yTitle": str}
    scatter:  series[i]["data"] is a list of {"x": .., "y": ..} and labels is [].
"""
from __future__ import annotations

from typing import Any, Optional

import numpy as np
import pandas as pd

CHART_TYPES = (
    "bar", "horizontal_bar", "stacked_bar", "line", "area",
    "scatter", "pie", "doughnut", "histogram",
)
AGGS = ("sum", "mean", "count", "min", "max", "median")
MAX_SCATTER_POINTS = 2000
MAX_CATEGORIES = 200
_PART_TO_WHOLE = ("pie", "doughnut")
_TIME_SERIES = ("line", "area")


class ChartSpecError(ValueError):
    """Bad chart spec; the message is written for the model so it can fix the call."""


def _need(df: pd.DataFrame, col: Optional[str], what: str) -> str:
    if not col:
        raise ChartSpecError(f"`{what}` is required for this chart type.")
    if col not in df.columns:
        raise ChartSpecError(f"Column '{col}' (for `{what}`) not found. Available: {list(df.columns)}")
    return col


def _numeric(df: pd.DataFrame, col: str, what: str) -> pd.Series:
    s = pd.to_numeric(df[col], errors="coerce")
    if s.notna().sum() == 0:
        raise ChartSpecError(f"Column '{col}' (for `{what}`) is not numeric.")
    return s


def _clean(v: Any) -> Any:
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return None if f != f or f in (float("inf"), float("-inf")) else round(f, 6)
    return v


def _label_series(s: pd.Series, time_grain: Optional[str]) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(s):
        fmt = {"year": "%Y", "month": "%Y-%m", "day": "%Y-%m-%d"}.get(time_grain or "day", "%Y-%m-%d")
        return s.dt.strftime(fmt)
    if time_grain:
        parsed = pd.to_datetime(s, errors="coerce")
        if parsed.notna().mean() > 0.8:
            return _label_series(parsed, time_grain)
    return s.astype("string")


def frame_from_columns(columns: list[dict]) -> pd.DataFrame:
    """Legacy input: `columns=[{name, values}, ...]` -> DataFrame."""
    lengths = {len(c["values"]) for c in columns}
    if len(lengths) != 1:
        raise ChartSpecError(
            "All columns must have the same length, got "
            + ", ".join(f"{c['name']}={len(c['values'])}" for c in columns)
        )
    return pd.DataFrame({c["name"]: c["values"] for c in columns})


def prepare(
    df: pd.DataFrame,
    *,
    chart_type: str,
    x: Optional[str] = None,
    y: Optional[list[str]] = None,
    agg: str = "sum",
    series_by: Optional[str] = None,
    top_n: Optional[int] = None,
    sort: Optional[str] = None,
    bins: int = 10,
    time_grain: Optional[str] = None,
    legacy: bool = False,
) -> dict:
    if chart_type not in CHART_TYPES:
        raise ChartSpecError(f"Unknown chart_type '{chart_type}'. Use one of {list(CHART_TYPES)}.")
    if agg not in AGGS:
        raise ChartSpecError(f"Unknown agg '{agg}'. Use one of {list(AGGS)}.")
    y = list(y or [])

    if legacy:  # first non-numeric column = labels, every numeric column = a series (old behaviour)
        numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        labels_col = next((c for c in df.columns if c not in numeric), None)
        if labels_col is None or not numeric:
            raise ChartSpecError("Need one label column (type 'string') and at least one numeric column.")
        x, y, agg = labels_col, numeric, "sum"

    if chart_type == "histogram":
        return _histogram(df, x, bins)
    if chart_type == "scatter":
        return _scatter(df, x, y, series_by)

    x = _need(df, x, "x")
    if agg == "count":
        y = y or [x]
    if not y:
        raise ChartSpecError("`y` (column(s) to plot) is required, or use agg='count'.")
    for col in y:
        _need(df, col, "y")
    if series_by:
        _need(df, series_by, "series_by")
        if len(y) != 1:
            raise ChartSpecError("`series_by` needs exactly one `y` column.")
        if chart_type in _PART_TO_WHOLE:
            raise ChartSpecError("`series_by` is not supported for pie/doughnut.")
    if chart_type in _PART_TO_WHOLE and len(y) != 1:
        raise ChartSpecError("pie/doughnut take exactly one `y` column.")

    work = pd.DataFrame({"__x": _label_series(df[x], time_grain)})
    for col in y:
        work[col] = df[col] if agg == "count" else _numeric(df, col, "y")
    if series_by:
        work["__s"] = df[series_by].astype("string")
    work = work.dropna(subset=["__x"])

    keys = ["__x"] + (["__s"] if series_by else [])
    grouped = work.groupby(keys, dropna=True)[y].agg(agg if agg != "count" else "count")
    if series_by:
        wide = grouped[y[0]].unstack("__s")
    else:
        wide = grouped

    if chart_type in _TIME_SERIES:
        wide = wide.sort_index()
        effective_sort = sort or "label"
    elif chart_type in _PART_TO_WHOLE or chart_type in ("bar", "horizontal_bar", "stacked_bar"):
        effective_sort = sort or "desc"
    else:
        effective_sort = sort or "none"

    if effective_sort in ("asc", "desc"):
        wide = wide.assign(__t=wide.sum(axis=1, min_count=1)).sort_values("__t", ascending=effective_sort == "asc").drop(columns="__t")
    elif effective_sort == "label":
        wide = wide.sort_index()

    if top_n and len(wide) > top_n:
        if chart_type in _PART_TO_WHOLE and agg in ("sum", "count"):
            rest = wide.iloc[top_n:].sum(axis=0, min_count=1)
            wide = pd.concat([wide.iloc[:top_n], rest.to_frame("Other").T])
        else:
            wide = wide.iloc[:top_n]
    if len(wide) > MAX_CATEGORIES:
        raise ChartSpecError(
            f"{len(wide)} categories is too many to read in a chart (max {MAX_CATEGORIES}). "
            "Set `top_n` (e.g. 10-20), or aggregate to a coarser column / `time_grain`."
        )

    series = [
        {"name": str(col), "data": [_clean(v) for v in wide[col].tolist()]}
        for col in wide.columns
    ]
    return {
        "type": chart_type,
        "labels": [str(i) for i in wide.index.tolist()],
        "series": series,
        "xTitle": x,
        "yTitle": (y[0] if len(y) == 1 else "") if agg != "count" else "count",
        "agg": agg,
    }


def _histogram(df: pd.DataFrame, x: Optional[str], bins: int) -> dict:
    x = _need(df, x, "x")
    vals = _numeric(df, x, "x").dropna()
    bins = max(2, min(int(bins or 10), 100))
    counts, edges = np.histogram(vals.to_numpy(), bins=bins)
    labels = [f"{_fmt(edges[i])} – {_fmt(edges[i + 1])}" for i in range(len(counts))]
    return {
        "type": "histogram",
        "labels": labels,
        "series": [{"name": "count", "data": [int(c) for c in counts]}],
        "xTitle": x,
        "yTitle": "count",
        "agg": "count",
    }


def _fmt(v: float) -> str:
    return f"{v:.0f}" if abs(v) >= 100 or float(v).is_integer() else f"{v:.2f}"


def _scatter(df: pd.DataFrame, x: Optional[str], y: list[str], series_by: Optional[str]) -> dict:
    x = _need(df, x, "x")
    if len(y) != 1:
        raise ChartSpecError("scatter needs exactly one `y` column.")
    ycol = _need(df, y[0], "y")
    pts = pd.DataFrame({"x": _numeric(df, x, "x"), "y": _numeric(df, ycol, "y")})
    if series_by:
        pts["s"] = df[_need(df, series_by, "series_by")].astype("string")
    pts = pts.dropna(subset=["x", "y"])
    if pts.empty:
        raise ChartSpecError("No rows with both x and y numeric.")
    total = len(pts)
    if total > MAX_SCATTER_POINTS:
        pts = pts.sample(MAX_SCATTER_POINTS, random_state=0)

    def pack(frame: pd.DataFrame) -> list[dict]:
        return [{"x": _clean(a), "y": _clean(b)} for a, b in zip(frame["x"], frame["y"])]

    if series_by:
        groups = list(pts.groupby("s"))[:12]
        series = [{"name": str(name), "data": pack(g)} for name, g in groups]
    else:
        series = [{"name": f"{ycol} vs {x}", "data": pack(pts)}]
    return {
        "type": "scatter",
        "labels": [],
        "series": series,
        "xTitle": x,
        "yTitle": ycol,
        "agg": "none",
        "sampled_from": total if total > MAX_SCATTER_POINTS else None,
    }


def describe(payload: dict) -> str:
    n = len(payload["labels"]) or sum(len(s["data"]) for s in payload["series"])
    s = len(payload["series"])
    extra = f" (sampled from {payload['sampled_from']})" if payload.get("sampled_from") else ""
    return f"{payload['type']}: {n} {'points' if payload['type'] == 'scatter' else 'categories'}{extra}, {s} series"
