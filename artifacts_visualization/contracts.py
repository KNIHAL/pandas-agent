"""Pydantic contracts for artifacts-visualization tools.

Mirrors the ChartColumn/data shape already used by the underlying
BarChartGenerator/LineChartGenerator/PieChartGenerator.generate() (a
'columns' list of {name, type, examples}), just given a schema so the
tool-gateway can validate input/output.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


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


class GenerateChartInput(BaseModel):
    chart_type: Literal["bar", "line", "pie"] = Field(
        description="Which chart generator to use."
    )
    columns: list[ChartColumn] = Field(
        description="One row of column data: a labels column (type='string') "
        "plus one or more value columns (type='number')."
    )
    title: str = Field(default="Chart", description="Chart title.")


class GenerateChartOutput(BaseModel):
    status: Literal["SUCCESS"]
    html_path: str
    chart_type: str


class ExportDatasetInput(BaseModel):
    format: Literal["csv", "excel", "pdf"] = Field(description="Export file format.")
    data: list[dict] = Field(description="Rows to export, e.g. [{'col': value, ...}, ...].")
    title: str = Field(default="Dataset", description="Used as the PDF title; ignored for csv/excel.")
    filename_prefix: str = Field(default="dataset", description="Prefix for the generated filename.")


class ExportDatasetOutput(BaseModel):
    status: Literal["SUCCESS"]
    format: str
    file_path: str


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
