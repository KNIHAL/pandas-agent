"""Pydantic contracts for artifacts-visualization tools.

generate_chart takes a `dataset_id` + column names (preferred, token-cheap) or the
legacy literal `columns` list of {name, type, values}.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class ChartColumn(BaseModel):
    """One column of chart data.

    The generators read `type` and `examples` (an old name: it holds the real
    data, not samples). LLMs repeatedly sent `values` or omitted `type`, which
    providers rejected at the schema level, so only `name` is required here;
    `values` is the documented field, `examples` stays as an alias, and `type`
    is inferred when missing. After validation `type`, `values` and `examples`
    are all populated, so the generators work unchanged.
    """

    name: str | None = Field(default=None, description="Column name, e.g. 'customer_state'. Required.")
    type: Literal["string", "number"] | None = Field(
        default=None,
        description="'string' for the labels column, 'number' for value columns. Inferred from the values if omitted.",
    )
    values: list | None = Field(
        default=None,
        description="The column's actual values in row order. Every column must have the same length.",
    )
    examples: list | None = Field(default=None, description="Alias of `values` (older name).")

    @model_validator(mode="after")
    def _resolve_values_and_type(self) -> "ChartColumn":
        # Validation lives here (not as required/minItems in the JSON schema) on
        # purpose: providers such as Groq reject a schema-violating generation
        # with a generic 400 the model can't learn from, whereas an error raised
        # here comes back to the model as a readable tool result it can fix.
        if not self.name:
            raise ValueError("Every column needs a `name`.")
        data = self.values if self.values is not None else self.examples
        if not data:
            raise ValueError(
                f"Column '{self.name}' has no `values`. Pass the column's actual data "
                "(e.g. the labels and numbers from your previous result), not an empty list."
            )
        self.values = data
        self.examples = data
        if self.type is None:
            numeric = len(data) > 0 and all(
                isinstance(v, (int, float)) and not isinstance(v, bool) for v in data
            )
            self.type = "number" if numeric else "string"
        return self


ChartType = Literal[
    "bar", "horizontal_bar", "stacked_bar", "line", "area",
    "scatter", "pie", "doughnut", "histogram",
]


class GenerateChartInput(BaseModel):
    """Preferred: pass `dataset_id` plus column names; the tool aggregates, sorts and
    draws. Legacy: pass literal `columns` instead (small, already-aggregated data)."""

    chart_type: ChartType = Field(
        description="bar/horizontal_bar/stacked_bar: compare categories (use horizontal_bar for "
        "long labels); line/area: trend over an ordered x (dates); scatter: relationship between two "
        "numeric columns; pie/doughnut: share of a whole (<=8 slices); histogram: distribution of one "
        "numeric column."
    )
    dataset_id: str | None = Field(
        default=None, description="Dataset to chart (from load/execute_code). Preferred over `columns`."
    )
    x: str | None = Field(default=None, description="Column for the x axis / categories / histogram values.")
    y: list[str] | None = Field(
        default=None, description="Numeric column name(s) to plot, e.g. ['price']. Omit with agg='count'. "
        "Not used by histogram."
    )
    agg: Literal["sum", "mean", "count", "min", "max", "median"] = Field(
        default="sum", description="How to combine rows that share the same x."
    )
    series_by: str | None = Field(
        default=None, description="Optional column that splits the data into one series per value "
        "(needs one `y`; for stacked_bar, line, area, scatter)."
    )
    top_n: int | None = Field(default=None, ge=1, le=200, description="Keep only the top N categories "
        "(pie/doughnut fold the rest into 'Other').")
    sort: Literal["none", "asc", "desc", "label"] | None = Field(
        default=None, description="Category order. Default: desc for bar/pie, by x for line/area."
    )
    bins: int = Field(default=10, ge=2, le=100, description="Number of bins (histogram only).")
    time_grain: Literal["day", "month", "year"] | None = Field(
        default=None, description="If x is a date, group it by day/month/year."
    )
    columns: list[ChartColumn] | None = Field(
        default=None,
        description="Legacy: literal column data (a labels column plus numeric columns). "
        "Use `dataset_id` instead whenever the data is already loaded.",
    )
    title: str = Field(default="Chart", description="Chart title.")

    @field_validator("y", mode="before")
    @classmethod
    def _y_may_be_a_single_name(cls, v):
        return [v] if isinstance(v, str) else v

    @model_validator(mode="after")
    def _one_source(self) -> "GenerateChartInput":
        if bool(self.dataset_id) == bool(self.columns):
            raise ValueError("Provide exactly one of `dataset_id` (preferred) or `columns`.")
        return self


class GenerateChartOutput(BaseModel):
    status: Literal["SUCCESS"]
    html_path: str
    chart_type: str
    summary: str | None = Field(default=None, description="What was drawn, e.g. 'bar: 10 categories, 1 series'.")
    artifact_id: int | None = Field(default=None, description="Id of the Artifacts entry this chart was saved as.")


class ExportDatasetInput(BaseModel):
    format: Literal["csv", "excel", "pdf"] = Field(description="Export file format.")
    data: list[dict] = Field(description="Rows to export, e.g. [{'col': value, ...}, ...].")
    title: str = Field(default="Dataset", description="Used as the PDF title; ignored for csv/excel.")
    filename_prefix: str = Field(default="dataset", description="Prefix for the generated filename.")


class ExportDatasetOutput(BaseModel):
    status: Literal["SUCCESS"]
    format: str
    file_path: str
    artifact_id: int | None = Field(default=None, description="Id of the Artifacts entry this export was saved as.")


class ReportSection(BaseModel):
    heading: str
    body: str


class GenerateReportInput(BaseModel):
    title: str
    sections: list[ReportSection] = Field(description="Ordered heading/body sections of the report.")
    filename_prefix: str = Field(default="report")


class GenerateReportOutput(BaseModel):
    status: Literal["SUCCESS"]
    file_path: str
    artifact_id: int | None = Field(default=None, description="Id of the Artifacts entry this report was saved as.")


class FinalizeArtifactInput(BaseModel):
    artifact_type: Literal["chart", "csv", "excel", "pdf", "report"] = Field(
        description="What kind of artifact this is."
    )
    title: str
    file_path: str = Field(description="Path returned by generate_chart/export_dataset/generate_report.")
    generator_config: dict = Field(
        description="Exactly what's needed to reproduce it later, e.g. the original "
        "generate_chart/export_dataset/generate_report input."
    )


class FinalizeArtifactOutput(BaseModel):
    id: int
    artifact_type: str
    title: str
    file_path: str
    created_at: str


class ListArtifactsInput(BaseModel):
    artifact_type: Literal["chart", "csv", "excel", "pdf", "report"] | None = Field(
        default=None, description="Filter to one artifact type; omit to list all."
    )


class ListArtifactsOutput(BaseModel):
    artifacts: list[dict]


class RegenerateArtifactInput(BaseModel):
    artifact_id: int = Field(description="id of a previously finalized artifact.")


class RegenerateArtifactOutput(BaseModel):
    status: Literal["SUCCESS"]
    artifact_type: str
    file_path: str
