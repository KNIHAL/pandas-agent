"""Regression: compare_segments must not report 0 (-100%) for a segment that isn't in the data."""

import pandas as pd
import pytest

from investigation_engine.analytics.business import compare_segments


@pytest.fixture
def df():
    return pd.DataFrame({"state": ["SP", "SP", "RJ"], "revenue": [10.0, 5.0, 4.0]})


def test_missing_segment_raises_with_available_values(df):
    with pytest.raises(ValueError) as exc:
        compare_segments(df, "state", "revenue", "ZZ", "RJ")
    msg = str(exc.value)
    assert "ZZ" in msg and "state" in msg and "RJ" in msg and "SP" in msg


def test_both_missing_lists_both(df):
    with pytest.raises(ValueError) as exc:
        compare_segments(df, "state", "revenue", "AA", "BB")
    assert "AA" in str(exc.value) and "BB" in str(exc.value)


def test_present_segments_still_compare(df):
    result = compare_segments(df, "state", "revenue", "SP", "RJ")
    assert result["state"] == {"SP": 15.0, "RJ": 4.0}
    assert result["diff"] == 11.0
