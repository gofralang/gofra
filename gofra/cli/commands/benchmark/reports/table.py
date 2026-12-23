from typing import TYPE_CHECKING

from gofra.cli.commands.benchmark.reports._formatter import (
    format_reference_ratio,
    format_seconds,
)
from gofra.cli.commands.benchmark.types import CaseMeasurement
from libgofra import __commit__, __version__

if TYPE_CHECKING:
    from gofra.cli.commands.benchmark.report import ReportMetadata


def build_table_report(
    measurements: list[CaseMeasurement],
    metadata: "ReportMetadata",
) -> str:
    header = f"{'CASE':20} {'OPT':8} {'COMPILE':9} {'RUNTIME':10} {'VS C -O0':9}"

    lines = [
        f"Host: {metadata.host} | gofra {__version__} ({__commit__})",
        header,
        *(_render_row(measurement) for measurement in measurements),
    ]
    return "\n".join(lines) + "\n"


def _render_row(measurement: CaseMeasurement) -> str:
    opt_level = f"O{measurement.opt_level.value}"
    if measurement.error and measurement.runtime is None:
        return (
            f"{measurement.case.name:20} {opt_level:8} "
            f"FAILED: {measurement.error.splitlines()[0]}"
        )
    return (
        f"{measurement.case.name:20} {opt_level:8} "
        f"{format_seconds(measurement.compile_seconds):9} "
        f"{format_seconds(measurement.runtime_median):10} "
        f"{format_reference_ratio(measurement):9} "
    )
