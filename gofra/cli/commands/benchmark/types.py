"""Data transfer objects used by the benchmark command."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from libgofra.optimizer.config import OptLevel


@dataclass(slots=True, frozen=True)
class BenchmarkCase:
    """Single benchmark case with its sources and knobs."""

    name: str
    category: str
    source: Path
    reference: Path | None = None
    defines: dict[str, str] = field(default_factory=dict)
    quick_defines: dict[str, str] = field(default_factory=dict)
    repeats: int | None = None


@dataclass(slots=True, frozen=True)
class TimingStats:
    """Aggregated timing statistics for a set of samples (in seconds)."""

    repeats: int
    minimum: float
    median: float
    mean: float
    stdev: float

    def to_dict(self) -> dict[str, float | int]:
        return {
            "repeats": self.repeats,
            "min": self.minimum,
            "median": self.median,
            "mean": self.mean,
            "stdev": self.stdev,
        }


@dataclass(slots=True, frozen=True)
class CompileMeasurement:
    """Result of compiling a single case at a single optimization level."""

    seconds: float
    stages: dict[str, float]
    binary: Path
    binary_size: int


@dataclass(slots=True, frozen=True)
class RuntimeMeasurement:
    """Result of executing a compiled binary multiple times."""

    stats: TimingStats
    stdout: str


@dataclass(slots=True, frozen=True)
class ReferenceMeasurement:
    """Measurement of a C reference implementation."""

    compiler: str
    opt_level: str
    compile_seconds: float
    runtime: RuntimeMeasurement


@dataclass(slots=True)
class CaseMeasurement:
    """Everything measured for one case at one optimization level."""

    case: BenchmarkCase
    opt_level: OptLevel
    defines: dict[str, str] = field(default_factory=dict)
    compile: CompileMeasurement | None = None
    runtime: RuntimeMeasurement | None = None
    references: dict[str, ReferenceMeasurement] = field(default_factory=dict)
    error: str | None = None

    @property
    def runtime_median(self) -> float | None:
        return self.runtime.stats.median if self.runtime else None

    @property
    def compile_seconds(self) -> float | None:
        return self.compile.seconds if self.compile else None
