"""Arguments of the `gofra benchmark` command."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from argparse import Namespace

    from libgofra.optimizer.config import OptLevel

    from .report import ReportFormat

DEFAULT_REPEATS = 10
DEFAULT_WARMUP = 2
DEFAULT_TIMEOUT_SECONDS = 600.0


@dataclass(slots=True, frozen=True)
class BenchmarkArguments:
    """Parsed arguments of the benchmark command."""

    suite: Path | None

    opt_levels: list[OptLevel]

    repeats: int | None
    warmup: int | None
    quick: bool

    report_format: ReportFormat
    output: Path | None

    compare: Path | None

    enable_reference: bool
    timeout: float

    verbose: bool


def parse_arguments(namespace: Namespace) -> BenchmarkArguments:
    """Convert argparse namespace into typed arguments."""
    return BenchmarkArguments(
        suite=Path(namespace.suite) if namespace.suite else None,
        opt_levels=list(namespace.opt_levels),
        repeats=namespace.repeats,
        warmup=namespace.warmup,
        quick=bool(namespace.quick),
        report_format=namespace.format,
        output=Path(namespace.output) if namespace.output else None,
        compare=Path(namespace.compare) if namespace.compare else None,
        enable_reference=not bool(namespace.no_reference),
        timeout=float(namespace.timeout),
        verbose=bool(namespace.verbose),
    )
