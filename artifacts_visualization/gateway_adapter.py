"""Wraps artifacts_visualization's generation/export logic as tool_gateway
ToolContracts.

generate_chart/export_dataset/generate_report produce "working" files.
finalize_artifact/list_artifacts/regenerate_artifact are the persistence
layer on top (spec.md's Finalized Dataset/Artifact stage): finalize_artifact
records a working output's generator_config so regenerate_artifact can
rebuild the file later from the same analysis result, with no re-analysis.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Optional

from tool_gateway.contracts import FailureBehavior, Permission, ToolContract

from artifacts_visualization.contracts import (
    ExportDatasetInput,
    ExportDatasetOutput,
    FinalizeArtifactInput,
    FinalizeArtifactOutput,
    GenerateChartInput,
    GenerateChartOutput,
    GenerateReportInput,
    GenerateReportOutput,
    ListArtifactsInput,
    ListArtifactsOutput,
    RegenerateArtifactInput,
    RegenerateArtifactOutput,
    ReportSection,
)
from artifacts_visualization import chart_data, chart_html
from artifacts_visualization.exporters import (
    export_csv,
    export_excel,
    export_pdf_table,
    export_report,
)
from artifacts_visualization.repository import ArtifactRepository

if TYPE_CHECKING:
    import pandas as pd

logger = logging.getLogger(__name__)

_EXPORTERS = {
    "csv": lambda data, title, prefix: export_csv(data, prefix),
    "excel": lambda data, title, prefix: export_excel(data, prefix),
    "pdf": lambda data, title, prefix: export_pdf_table(data, title, prefix),
}


def make_artifacts_visualization_contracts(
    repo: ArtifactRepository,
    timeout_seconds: float = 15.0,
    *,
    dataset_resolver: Optional[Callable[[str], "pd.DataFrame"]] = None,
    auto_finalize: bool = True,
) -> list[ToolContract]:
    """Build all artifacts-visualization ToolContracts for a given repository.

    `dataset_resolver(dataset_id) -> DataFrame` is injected (wired in the runtime) so this
    module does not depend on the connectors package.

    With `auto_finalize` (default), every chart/export/report the tools produce is also
    recorded as an artifact, so it appears in the Artifacts page without the agent having
    to call finalize_artifact (which stays available and is idempotent per file).
    """

    def _frame(inp: GenerateChartInput) -> "pd.DataFrame":
        if inp.dataset_id:
            if dataset_resolver is None:
                raise ValueError("dataset_id is not supported here (no dataset resolver); pass `columns`.")
            try:
                return dataset_resolver(inp.dataset_id)
            except KeyError as exc:
                raise ValueError(f"Unknown dataset_id '{inp.dataset_id}'.") from exc
        return chart_data.frame_from_columns([{"name": c.name, "values": c.values} for c in inp.columns])

    def _build_chart(inp: GenerateChartInput) -> GenerateChartOutput:
        payload = chart_data.prepare(
            _frame(inp),
            chart_type=inp.chart_type,
            x=inp.x,
            y=inp.y,
            agg=inp.agg,
            series_by=inp.series_by,
            top_n=inp.top_n,
            sort=inp.sort,
            bins=inp.bins,
            time_grain=inp.time_grain,
            legacy=bool(inp.columns) and inp.x is None,
        )
        payload["subtitle"] = chart_data.describe(payload)
        html_path, _ = chart_html.save_chart(payload, inp.title)
        return GenerateChartOutput(
            status="SUCCESS", html_path=html_path, chart_type=inp.chart_type, summary=payload["subtitle"]
        )

    def _build_export(inp: ExportDatasetInput) -> ExportDatasetOutput:
        exporter = _EXPORTERS[inp.format]
        path = exporter(inp.data, inp.title, inp.filename_prefix)
        return ExportDatasetOutput(status="SUCCESS", format=inp.format, file_path=path)

    def _build_report(inp: GenerateReportInput) -> GenerateReportOutput:
        sections = [s.model_dump() for s in inp.sections]
        path = export_report(inp.title, sections, inp.filename_prefix)
        return GenerateReportOutput(status="SUCCESS", file_path=path)

    def _register(artifact_type: str, title: str, file_path: str, config: dict) -> int | None:
        """Record a working output as an artifact. Best-effort: a storage failure must not fail the tool."""
        if not auto_finalize:
            return None
        try:
            record = repo.finalize(
                artifact_type=artifact_type, title=title, file_path=file_path, generator_config=config
            )
            return record["id"]
        except Exception:  # noqa: BLE001 - registration is best-effort
            logger.warning("Could not register %s artifact %s", artifact_type, file_path, exc_info=True)
            return None

    def generate_chart(inp: GenerateChartInput) -> GenerateChartOutput:
        out = _build_chart(inp)
        out.artifact_id = _register("chart", inp.title, out.html_path, inp.model_dump(mode="json"))
        return out

    def export_dataset(inp: ExportDatasetInput) -> ExportDatasetOutput:
        out = _build_export(inp)
        out.artifact_id = _register(inp.format, inp.title, out.file_path, inp.model_dump(mode="json"))
        return out

    def generate_report(inp: GenerateReportInput) -> GenerateReportOutput:
        out = _build_report(inp)
        out.artifact_id = _register("report", inp.title, out.file_path, inp.model_dump(mode="json"))
        return out

    def finalize_artifact(inp: FinalizeArtifactInput) -> FinalizeArtifactOutput:
        record = repo.finalize(
            artifact_type=inp.artifact_type,
            title=inp.title,
            file_path=inp.file_path,
            generator_config=inp.generator_config,
        )
        return FinalizeArtifactOutput(
            id=record["id"],
            artifact_type=record["artifact_type"],
            title=record["title"],
            file_path=record["file_path"],
            created_at=record["created_at"],
        )

    def list_artifacts(inp: ListArtifactsInput) -> ListArtifactsOutput:
        return ListArtifactsOutput(artifacts=repo.list(inp.artifact_type))

    def regenerate_artifact(inp: RegenerateArtifactInput) -> RegenerateArtifactOutput:
        record = repo.get(inp.artifact_id)
        artifact_type = record["artifact_type"]
        config = record["generator_config"]

        if artifact_type == "chart":
            # Prefer a fresh render from the live dataset; fall back to the sidecar
            # saved with the original file when the dataset handle is gone.
            try:
                path = _build_chart(GenerateChartInput(**config)).html_path
            except (ValueError, KeyError):
                if not Path(record["file_path"]).with_suffix(".payload.json").exists():
                    raise
                path = chart_html.render_from_sidecar(record["file_path"])
        elif artifact_type in ("csv", "excel", "pdf"):
            export_inp = ExportDatasetInput(**config)
            path = _build_export(export_inp).file_path
        else:  # report
            report_inp = GenerateReportInput(
                title=config["title"],
                sections=[ReportSection(**s) for s in config["sections"]],
                filename_prefix=config.get("filename_prefix", "report"),
            )
            path = _build_report(report_inp).file_path

        return RegenerateArtifactOutput(status="SUCCESS", artifact_type=artifact_type, file_path=path)

    return [
        ToolContract(
            name="generate_chart",
            purpose="Draw an offline interactive chart (bar, horizontal_bar, stacked_bar, line, area, scatter, pie, doughnut, histogram). Pass dataset_id + x/y/agg and let the tool aggregate; no need to retype data.",
            input_schema=GenerateChartInput,
            output_schema=GenerateChartOutput,
            permission=Permission.ARTIFACT_WRITE,
            timeout_seconds=timeout_seconds,
            failure_behavior=FailureBehavior.RETURN_ERROR,
            handler=generate_chart,
        ),
        ToolContract(
            name="export_dataset",
            purpose="Export tabular data (rows) to CSV, Excel, or a PDF table.",
            input_schema=ExportDatasetInput,
            output_schema=ExportDatasetOutput,
            permission=Permission.ARTIFACT_WRITE,
            timeout_seconds=timeout_seconds,
            failure_behavior=FailureBehavior.RETURN_ERROR,
            handler=export_dataset,
        ),
        ToolContract(
            name="generate_report",
            purpose="Generate a PDF analysis report from a title and ordered heading/body sections.",
            input_schema=GenerateReportInput,
            output_schema=GenerateReportOutput,
            permission=Permission.ARTIFACT_WRITE,
            timeout_seconds=timeout_seconds,
            failure_behavior=FailureBehavior.RETURN_ERROR,
            handler=generate_report,
        ),
        ToolContract(
            name="finalize_artifact",
            purpose="Persist a working chart/export/report as a finalized artifact, storing how to "
            "reproduce it later.",
            input_schema=FinalizeArtifactInput,
            output_schema=FinalizeArtifactOutput,
            permission=Permission.ARTIFACT_WRITE,
            timeout_seconds=timeout_seconds,
            failure_behavior=FailureBehavior.RETURN_ERROR,
            handler=finalize_artifact,
        ),
        ToolContract(
            name="list_artifacts",
            purpose="List finalized artifacts, optionally filtered by type.",
            input_schema=ListArtifactsInput,
            output_schema=ListArtifactsOutput,
            permission=Permission.READ_DATA,
            timeout_seconds=timeout_seconds,
            failure_behavior=FailureBehavior.RETURN_ERROR,
            handler=list_artifacts,
        ),
        ToolContract(
            name="regenerate_artifact",
            purpose="Rebuild a finalized artifact's file from its stored generator_config -- no "
            "re-analysis needed.",
            input_schema=RegenerateArtifactInput,
            output_schema=RegenerateArtifactOutput,
            permission=Permission.ARTIFACT_WRITE,
            timeout_seconds=timeout_seconds,
            failure_behavior=FailureBehavior.RETURN_ERROR,
            handler=regenerate_artifact,
        ),
    ]
