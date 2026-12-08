from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from gofra.cli.commands.benchmark.types import CaseMeasurement
from libgofra import __commit__, __version__

if TYPE_CHECKING:
    from gofra.cli.commands.benchmark.report import ReportMetadata


def build_json_report(
    measurements: list[CaseMeasurement],
    metadata: "ReportMetadata",
) -> dict[str, Any]:
    """Build a machine-readable report payload."""
    return {
        "created_at": datetime.now(UTC).isoformat(),
        "host": metadata.host,
        "reference_compiler": metadata.reference_compiler,
        "gofra": {
            "version": __version__,
            "commit": __commit__,
        },
        "cases": [_measurement_to_json(m) for m in measurements],
    }


def _measurement_to_json(measurement: CaseMeasurement) -> dict[str, Any]:
    return {
        "name": measurement.case.name,
        "category": measurement.case.category,
        "opt_level": measurement.opt_level,
        "source": str(measurement.case.source),
        "defines": measurement.defines,
        "compile_seconds": (
            measurement.compile.seconds if measurement.compile else None
        ),
        "stages": measurement.compile.stages if measurement.compile else {},
        "binary_size": (
            measurement.compile.binary_size if measurement.compile else None
        ),
        "stdout": measurement.runtime.stdout if measurement.runtime else None,
        "runtime": (
            measurement.runtime.stats.to_dict() if measurement.runtime else None
        ),
        "references": {
            opt: {
                "compiler": reference.compiler,
                "opt_level": reference.opt_level,
                "compile_seconds": reference.compile_seconds,
                "runtime": reference.runtime.stats.to_dict(),
            }
            for opt, reference in measurement.references.items()
        },
        "error": measurement.error,
    }
