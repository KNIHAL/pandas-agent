"""Regression: LLMs sent chart columns as {name, values} (no `type`) and providers rejected
the call at schema level, so the chart question never completed in real-data testing."""

import pytest
from pydantic import ValidationError

from artifacts_visualization.contracts import ChartColumn, GenerateChartInput


def test_values_without_type_is_accepted_and_inferred():
    inp = GenerateChartInput(
        chart_type="bar",
        columns=[
            {"name": "state", "values": ["SP", "RJ"]},
            {"name": "orders", "values": [10, 4]},
        ],
    )
    cols = [c.model_dump() for c in inp.columns]
    assert cols[0]["type"] == "string" and cols[0]["examples"] == ["SP", "RJ"]
    assert cols[1]["type"] == "number" and cols[1]["examples"] == [10, 4]


def test_legacy_examples_field_still_works():
    col = ChartColumn(name="n", type="number", examples=[1, 2])
    assert col.values == [1, 2] and col.examples == [1, 2]


def test_explicit_type_wins_over_inference():
    col = ChartColumn(name="year", type="string", values=[2016, 2017])
    assert col.type == "string"


def test_column_without_any_data_is_rejected():
    with pytest.raises(ValidationError):
        ChartColumn(name="empty")


def test_json_schema_only_requires_name():
    # Provider-side schema validation must not demand `type` or `examples`.
    schema = GenerateChartInput.model_json_schema()
    assert schema["$defs"]["ChartColumn"]["required"] == ["name"]
