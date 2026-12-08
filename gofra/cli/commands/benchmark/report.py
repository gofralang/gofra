"""Rendering and comparison of benchmark results."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from gofra.cli.commands.benchmark.reports.json import build_json_report
from gofra.cli.commands.benchmark.reports.table import build_table_report

if TYPE_CHECKING:
    from .types import CaseMeasurement


ReportFormat = Literal["table", "json"]


@dataclass(slots=True, frozen=True)
class ReportMetadata:
    """Host and toolchain information attached to a report."""

    host: str
    reference_compiler: str | None


def render_report(
    measurements: list[CaseMeasurement],
    metadata: ReportMetadata,
    report_format: ReportFormat,
) -> str:
    """Render measurements in the requested format."""
    match report_format:
        case "table":
            return build_table_report(measurements, metadata)
        case "json":
            report = build_json_report(measurements, metadata)
            return json.dumps(report, indent=2) + "\n"
