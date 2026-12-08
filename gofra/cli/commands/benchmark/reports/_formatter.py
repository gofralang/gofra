from gofra.cli.commands.benchmark.types import CaseMeasurement


def format_seconds(value: float | None) -> str:
    if value is None:
        return "-"
    if value < 1:
        return f"{value * 1000:.2f}ms"
    return f"{value:.2f}s"


def format_reference_ratio(measurement: CaseMeasurement) -> str:
    reference = measurement.references.get("O0")
    if reference is None or measurement.runtime is None:
        return "-"
    if measurement.runtime.stats.median <= 0:
        return "-"
    ratio = measurement.runtime.stats.median / reference.runtime.stats.median
    return f"{format_seconds(reference.runtime.stats.median)} ({ratio:.2f}x)"
