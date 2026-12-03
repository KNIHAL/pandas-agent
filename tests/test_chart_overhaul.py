"""Chart overhaul: dataset-driven charts, all chart types, offline self-contained HTML."""
import json
import re
from pathlib import Path

import pandas as pd
import pytest

from artifacts_visualization import chart_data
from artifacts_visualization.chart_html import render_html
from artifacts_visualization.db import make_engine, make_session_factory
from artifacts_visualization.gateway_adapter import make_artifacts_visualization_contracts
from artifacts_visualization.repository import ArtifactRepository
from tool_gateway.contracts import Permission
from tool_gateway.gateway import ToolGateway

TYPES = ["bar", "horizontal_bar", "stacked_bar", "line", "area", "scatter", "pie", "doughnut", "histogram"]


@pytest.fixture
def df():
    return pd.DataFrame({
        "cat": ["a", "b", "c", "a", "b", "a", "d"],
        "grp": ["x", "x", "y", "y", "x", "y", "x"],
        "val": [10, 20, 5, 30, 1, 4, 7],
        "other": [1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5],
        "day": pd.to_datetime(["2024-01-05", "2024-01-20", "2024-02-02", "2024-02-10",
                               "2024-03-01", "2024-03-15", "2024-03-30"]),
    })


@pytest.fixture
def env(df):
    datasets = {"d1": df}
    repo = ArtifactRepository(make_session_factory(make_engine(":memory:")))
    gw = ToolGateway(granted_permissions={Permission.ARTIFACT_WRITE, Permission.READ_DATA})
    for c in make_artifacts_visualization_contracts(repo, dataset_resolver=lambda i: datasets[i]):
        gw.register(c)
    return gw, datasets


def chart(gw, **kw):
    r = gw.invoke("generate_chart", kw)
    assert r.success, r.error
    return r.data


# --- data preparation -------------------------------------------------------

def test_bar_aggregates_and_sorts_desc(df):
    p = chart_data.prepare(df, chart_type="bar", x="cat", y=["val"], agg="sum")
    assert p["labels"] == ["a", "b", "d", "c"] or p["labels"][0] == "a"
    assert dict(zip(p["labels"], p["series"][0]["data"])) == {"a": 44, "b": 21, "c": 5, "d": 7}
    assert p["series"][0]["data"] == sorted(p["series"][0]["data"], reverse=True)


def test_count_needs_no_y(df):
    p = chart_data.prepare(df, chart_type="bar", x="cat", agg="count")
    assert dict(zip(p["labels"], p["series"][0]["data"])) == {"a": 3, "b": 2, "c": 1, "d": 1}


def test_top_n_limits_bars_and_folds_pie_into_other(df):
    bar = chart_data.prepare(df, chart_type="bar", x="cat", y=["val"], top_n=2)
    assert len(bar["labels"]) == 2
    pie = chart_data.prepare(df, chart_type="pie", x="cat", y=["val"], top_n=2)
    assert pie["labels"][-1] == "Other" and sum(pie["series"][0]["data"]) == 77


def test_series_by_makes_one_series_per_value(df):
    p = chart_data.prepare(df, chart_type="stacked_bar", x="cat", y=["val"], series_by="grp")
    assert {s["name"] for s in p["series"]} == {"x", "y"}


def test_line_is_ordered_by_x_and_time_grain_groups(df):
    p = chart_data.prepare(df, chart_type="line", x="day", y=["val"], time_grain="month")
    assert p["labels"] == ["2024-01", "2024-02", "2024-03"]
    assert p["series"][0]["data"] == [30, 35, 12]


def test_histogram_bins_cover_all_rows(df):
    p = chart_data.prepare(df, chart_type="histogram", x="val", bins=4)
    assert len(p["labels"]) == 4 and sum(p["series"][0]["data"]) == len(df)


def test_scatter_points_and_sampling():
    big = pd.DataFrame({"a": range(5000), "b": range(5000)})
    p = chart_data.prepare(big, chart_type="scatter", x="a", y=["b"])
    assert len(p["series"][0]["data"]) == chart_data.MAX_SCATTER_POINTS and p["sampled_from"] == 5000


def test_nan_values_become_null(df):
    d = df.copy()
    d.loc[0, "val"] = None
    p = chart_data.prepare(d, chart_type="line", x="cat", y=["val"], sort="label")
    json.dumps(p, allow_nan=False)  # must not raise


@pytest.mark.parametrize("kw,msg", [
    (dict(chart_type="bar", x="nope", y=["val"]), "not found"),
    (dict(chart_type="bar", x="cat", y=["cat"]), "not numeric"),
    (dict(chart_type="bar", x="cat"), "`y`"),
    (dict(chart_type="pie", x="cat", y=["val", "other"]), "exactly one"),
    (dict(chart_type="scatter", x="val", y=["val", "other"]), "exactly one"),
    (dict(chart_type="bar", x="cat", y=["val"], agg="mode"), "Unknown agg"),
])
def test_bad_specs_give_readable_errors(df, kw, msg):
    with pytest.raises(chart_data.ChartSpecError, match=msg):
        chart_data.prepare(df, **kw)


def test_too_many_categories_asks_for_top_n():
    d = pd.DataFrame({"k": [str(i) for i in range(300)], "v": range(300)})
    with pytest.raises(chart_data.ChartSpecError, match="top_n"):
        chart_data.prepare(d, chart_type="bar", x="k", y=["v"])


# --- HTML output ------------------------------------------------------------

def test_html_is_offline_and_has_no_size_controls():
    p = chart_data.prepare(pd.DataFrame({"k": ["a"], "v": [1]}), chart_type="bar", x="k", y=["v"])
    html = render_html(p, "T")
    assert not re.search(r"<script[^>]+src=", html) and "cdn." not in html.lower().split("chart.js v")[0]
    assert "canvasWidth" not in html and "canvasHeight" not in html and "Bar Width" not in html
    assert "Chart.js v4.4.7" in html


def test_title_and_labels_cannot_break_out_of_the_script():
    evil = "</script><img src=x onerror=alert(1)>"
    p = chart_data.prepare(pd.DataFrame({"k": [evil], "v": [1]}), chart_type="bar", x="k", y=["v"])
    html = render_html(p, evil)
    body = html.split("Chart.js v4.4.7", 1)[1]
    assert evil not in body and "<img src=x" not in body


def test_placeholder_text_in_data_is_not_substituted():
    p = chart_data.prepare(pd.DataFrame({"k": ["__CHARTJS__"], "v": [1]}), chart_type="bar", x="k", y=["v"])
    assert render_html(p, "__PAYLOAD__").count("Chart.js v4.4.7") == 1


# --- through the gateway ----------------------------------------------------

@pytest.mark.parametrize("ctype", TYPES)
def test_every_chart_type_renders_from_a_dataset_id(env, ctype):
    gw, _ = env
    kw = dict(chart_type=ctype, dataset_id="d1", x="cat", y=["val"], title=f"t-{ctype}")
    if ctype == "scatter":
        kw.update(x="val", y=["other"])
    if ctype == "histogram":
        kw.update(x="val", y=None)
    out = chart(gw, **kw)
    html = Path(out.html_path).read_text(encoding="utf-8")
    assert f'"type":"{ctype}"' in html and out.summary
    Path(out.html_path).unlink()
    Path(out.html_path).with_suffix(".payload.json").unlink()


def test_y_may_be_a_bare_string(env):
    gw, _ = env
    out = chart(gw, chart_type="bar", dataset_id="d1", x="cat", y="val")
    Path(out.html_path).unlink()


def test_exactly_one_data_source(env):
    gw, _ = env
    r = gw.invoke("generate_chart", {"chart_type": "bar", "x": "cat"})
    assert not r.success and r.error.type == "INVALID_INPUT"


def test_bad_column_comes_back_as_a_tool_error(env):
    gw, _ = env
    r = gw.invoke("generate_chart", {"chart_type": "bar", "dataset_id": "d1", "x": "zzz", "y": ["val"]})
    assert not r.success and "zzz" in str(r.error)


def test_regenerate_works_after_the_dataset_is_gone(env):
    gw, datasets = env
    cfg = {"chart_type": "bar", "dataset_id": "d1", "x": "cat", "y": ["val"], "title": "T"}
    out = chart(gw, **cfg)
    fin = gw.invoke("finalize_artifact", {
        "artifact_type": "chart", "title": "T", "file_path": out.html_path, "generator_config": cfg})
    assert fin.success
    datasets.clear()  # dataset handle no longer resolvable
    regen = gw.invoke("regenerate_artifact", {"artifact_id": fin.data.id})
    assert regen.success, regen.error
    assert regen.data.file_path != out.html_path and Path(regen.data.file_path).exists()
    for p in (out.html_path, regen.data.file_path):
        Path(p).unlink(missing_ok=True)
        Path(p).with_suffix(".payload.json").unlink(missing_ok=True)


def test_legacy_columns_still_work(env):
    gw, _ = env
    cols = [{"name": "p", "values": ["A", "B"]}, {"name": "r", "values": [1, 2]}]
    out = chart(gw, chart_type="pie", columns=cols)
    Path(out.html_path).unlink()
