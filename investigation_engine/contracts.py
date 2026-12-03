"""Pydantic input/output schemas for the 6 investigation-engine
gateway-exposed tools.

compare_segments and drill_down take a `dataset_id` (preferred, so the model
never retypes rows) or tiny inline `data` records. Resolving a dataset_id to a
DataFrame is injected by the wiring code (`dataset_resolver`), keeping this
module independent of connectors. See DECISIONS.md.
"""
from __future__ import annotations

from typing import Any, Optional, Union

from pydantic import BaseModel, Field, model_validator


class CreateHypothesisInput(BaseModel):
    investigation_id: str
    statement: str


class CreateHypothesisOutput(BaseModel):
    hypothesis_id: str
    statement: str
    status: str


class TestHypothesisInput(BaseModel):
    investigation_id: str
    hypothesis_id: str
    description: str
    passed: Optional[bool] = None


class TestHypothesisOutput(BaseModel):
    test_id: str
    hypothesis_id: str
    hypothesis_status: str
    passed: Optional[bool] = None


class _DatasetOrRows(BaseModel):
    """Mixin: the data to analyse is a dataset_id (preferred; the model never
    retypes rows) or, for tiny ad-hoc inputs, inline `data` rows. Exactly one."""

    dataset_id: Optional[str] = Field(
        default=None, description="Dataset to analyse (from fetch_dataset or execute_code). Preferred."
    )
    data: Optional[list[dict[str, Any]]] = Field(
        default=None, description="Inline rows, only for tiny inputs when there is no dataset_id."
    )

    @model_validator(mode="after")
    def _exactly_one_source(self):
        if (self.dataset_id is None) == (self.data is None):
            raise ValueError("Provide exactly one of `dataset_id` (preferred) or `data`.")
        return self


class CompareSegmentsInput(_DatasetOrRows):
    investigation_id: str
    segment_col: str
    metric_col: str
    segment_a: Any
    segment_b: Any
    agg: str = "sum"


class CompareSegmentsOutput(BaseModel):
    values: dict[str, float]
    diff: float
    change_a_vs_b: dict[str, float]


class DrillDownInput(_DatasetOrRows):
    investigation_id: str
    group_cols: Union[str, list[str]]
    metric_col: str
    agg: str = "sum"
    filter_col: Optional[str] = None
    filter_op: Optional[str] = None
    filter_value: Any = None
    top_n: Optional[int] = None


class DrillDownOutput(BaseModel):
    rows: list[dict[str, Any]]


class EvaluateEvidenceInput(BaseModel):
    investigation_id: str
    description: str
    test_id: Optional[str] = None
    contribution_pct: Optional[float] = None


class EvaluateEvidenceOutput(BaseModel):
    evidence_id: str
    test_id: Optional[str] = None
    investigation_status: str


class VerifyFindingInput(BaseModel):
    investigation_id: str
    statement: str
    evidence_ids: list[str]
    limitations: Optional[list[str]] = None


class VerifyFindingOutput(BaseModel):
    finding_id: str
    statement: str
    evidence_ids: list[str]
    limitations: list[str]
