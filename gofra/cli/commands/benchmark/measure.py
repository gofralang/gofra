"""Measurement of benchmark cases: compile time, runtime and C references."""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from os import environ
from pathlib import Path
from shutil import which
from statistics import mean, median, pstdev
from time import perf_counter_ns
from typing import TYPE_CHECKING

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label

from .types import (
    BenchmarkCase,
    CaseMeasurement,
    CompileMeasurement,
    ReferenceMeasurement,
    RuntimeMeasurement,
    TimingStats,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from libgofra.optimizer.config import OptLevel

NANOS_TO_SECONDS = 1_000_000_000
STAGE_TIMING_PATTERN = re.compile(r"\[INFO\] (?P<stage>.+?) took (?P<seconds>[0-9.]+)s")
C_REFERENCE_OPT_LEVELS = ("O0",)
C_COMPILER_CANDIDATES = ("clang", "cc", "gcc")


@dataclass(frozen=True, slots=True)
class GofraCompilationFailedError(DiagnosticSpec):
    code = "benchmark-gofra-compilation-failed"

    case_name: str
    opt_level: OptLevel
    returncode: int
    stdout_tail: str
    stderr_tail: str

    def message(self) -> str:
        return (
            f"gofra compilation of '{self.case_name}' (-O {self.opt_level.value}) "
            f"failed with exit code {self.returncode}"
        )

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (
            f"stdout: {self.stdout_tail}",
            f"stderr: {self.stderr_tail}",
        )

    def help(self) -> str | None:
        return None


@dataclass(frozen=True, slots=True)
class GofraCompilationProducedNoBinaryError(DiagnosticSpec):
    code = "benchmark-gofra-compilation-produced-no-binary"

    case_name: str
    opt_level: OptLevel
    binary_path: str

    def message(self) -> str:
        return (
            f"gofra compilation of '{self.case_name}' (-O {self.opt_level.value}) "
            f"produced no binary"
        )

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (f"expected binary at {self.binary_path}",)

    def help(self) -> str | None:
        return None


@dataclass(frozen=True, slots=True)
class NoTimingSamplesError(DiagnosticSpec):
    code = "benchmark-no-timing-samples"

    def message(self) -> str:
        return "no timing samples were collected"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ("at least one repeat is required to aggregate timing statistics",)

    def help(self) -> str | None:
        return None


@dataclass(frozen=True, slots=True)
class BenchmarkBinaryFailedError(DiagnosticSpec):
    code = "benchmark-binary-failed"

    binary_name: str
    returncode: int
    stderr_tail: str

    def message(self) -> str:
        return (
            f"benchmark binary '{self.binary_name}' failed with exit code "
            f"{self.returncode}"
        )

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (f"stderr: {self.stderr_tail}",)

    def help(self) -> str | None:
        return None


@dataclass(frozen=True, slots=True)
class CReferenceCompilationFailedError(DiagnosticSpec):
    code = "benchmark-c-reference-compilation-failed"

    case_name: str
    c_opt: str
    stderr_tail: str

    def message(self) -> str:
        return f"C reference compilation of '{self.case_name}' ({self.c_opt}) failed"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (f"stderr: {self.stderr_tail}",)

    def help(self) -> str | None:
        return None


def gofra_command_line() -> list[str]:
    """Command line prefix that invokes the same Gofra toolchain as this process."""
    return [sys.executable, "-m", "gofra"]


def find_c_compiler() -> str | None:
    """Locate a C compiler usable for reference implementations."""
    from_environment = environ.get("CC")
    if from_environment:
        return from_environment
    for candidate in C_COMPILER_CANDIDATES:
        path = which(candidate)
        if path:
            return path
    return None


def measure_case(  # noqa: PLR0913
    case: BenchmarkCase,
    *,
    opt_level: OptLevel,
    repeats: int,
    warmup: int,
    timeout: float,
    include_paths: list[Path],
    defines: dict[str, str],
    workdir: Path,
    enable_reference: bool,
) -> CaseMeasurement:
    """Compile, execute and optionally compare a single case at one optimization level."""
    measurement = CaseMeasurement(case=case, opt_level=opt_level, defines=dict(defines))
    try:
        measurement.compile = compile_case(
            case,
            opt_level=opt_level,
            include_paths=include_paths,
            defines=defines,
            workdir=workdir,
            timeout=timeout,
        )
        measurement.runtime = measure_binary(
            measurement.compile.binary,
            repeats=repeats,
            warmup=warmup,
            timeout=timeout,
        )
        if enable_reference and case.reference is not None:
            _measure_references(
                measurement,
                repeats=repeats,
                warmup=warmup,
                timeout=timeout,
                defines=defines,
                workdir=workdir,
            )
            _validate_reference_output(measurement)
    except (FatalError, subprocess.TimeoutExpired, OSError) as e:
        measurement.error = str(e)
    return measurement


def compile_case(  # noqa: PLR0913
    case: BenchmarkCase,
    *,
    opt_level: OptLevel,
    include_paths: list[Path],
    defines: dict[str, str],
    workdir: Path,
    timeout: float,
) -> CompileMeasurement:
    """Compile a case with the Gofra CLI and measure wall-clock time and stages."""
    binary = workdir / f"{case.name}-O{opt_level.value}"
    cache = workdir / "cache"

    command = [
        *gofra_command_line(),
        "build",
        str(case.source),
        "-O",
        opt_level.value,
        "-o",
        str(binary),
        "--cache-dir",
        str(cache),
        "-v",
    ]
    for include in include_paths:
        command += ["-I", str(include)]
    for name, value in defines.items():
        command += ["-D", f"{name}={value}"]

    start = perf_counter_ns()
    process = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    seconds = (perf_counter_ns() - start) / NANOS_TO_SECONDS

    if process.returncode != 0:
        raise FatalError(
            GofraCompilationFailedError(
                case_name=case.name,
                opt_level=opt_level,
                returncode=process.returncode,
                stdout_tail=_tail(process.stdout),
                stderr_tail=_tail(process.stderr),
            ),
        )
    if not binary.exists():
        raise FatalError(
            GofraCompilationProducedNoBinaryError(
                case_name=case.name,
                opt_level=opt_level,
                binary_path=str(binary),
            ),
        )

    return CompileMeasurement(
        seconds=seconds,
        stages=parse_stage_timings(process.stdout),
        binary=binary,
        binary_size=binary.stat().st_size,
    )


def parse_stage_timings(output: str) -> dict[str, float]:
    """Extract per-stage timings from verbose compiler output."""
    stages: dict[str, float] = {}
    for match in STAGE_TIMING_PATTERN.finditer(output):
        stages[match.group("stage").strip()] = float(match.group("seconds"))
    return stages


def measure_binary(
    binary: Path,
    *,
    repeats: int,
    warmup: int,
    timeout: float,
) -> RuntimeMeasurement:
    """Execute a binary several times and aggregate its runtime."""
    stdout = ""
    for _ in range(warmup):
        process = _run_binary(binary, timeout=timeout)
        stdout = process.stdout

    samples: list[float] = []
    for _ in range(repeats):
        start = perf_counter_ns()
        process = _run_binary(binary, timeout=timeout)
        samples.append((perf_counter_ns() - start) / NANOS_TO_SECONDS)
        stdout = process.stdout

    return RuntimeMeasurement(stats=aggregate_samples(samples), stdout=stdout)


def aggregate_samples(samples: list[float]) -> TimingStats:
    """Aggregate raw timing samples into statistics."""
    if not samples:
        raise FatalError(NoTimingSamplesError())
    return TimingStats(
        repeats=len(samples),
        minimum=min(samples),
        median=median(samples),
        mean=mean(samples),
        stdev=pstdev(samples),
    )


def _run_binary(binary: Path, *, timeout: float) -> subprocess.CompletedProcess[str]:
    process = subprocess.run(
        [str(binary)],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if process.returncode != 0:
        raise FatalError(
            BenchmarkBinaryFailedError(
                binary_name=binary.name,
                returncode=process.returncode,
                stderr_tail=_tail(process.stderr),
            ),
        )
    return process


def _measure_references(  # noqa: PLR0913
    measurement: CaseMeasurement,
    *,
    repeats: int,
    warmup: int,
    timeout: float,
    defines: dict[str, str],
    workdir: Path,
) -> None:
    case = measurement.case
    assert case.reference is not None
    compiler = find_c_compiler()
    if compiler is None:
        return

    for c_opt in C_REFERENCE_OPT_LEVELS:
        reference_binary = workdir / f"{case.name}-c-{c_opt}"
        command = [
            compiler,
            f"-{c_opt}",
            str(case.reference),
            "-o",
            str(reference_binary),
        ]
        for name, value in defines.items():
            command.append(f"-D{name}={value}")

        start = perf_counter_ns()
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        seconds = (perf_counter_ns() - start) / NANOS_TO_SECONDS
        if process.returncode != 0:
            raise FatalError(
                CReferenceCompilationFailedError(
                    case_name=case.name,
                    c_opt=c_opt,
                    stderr_tail=_tail(process.stderr),
                ),
            )

        measurement.references[c_opt] = ReferenceMeasurement(
            compiler=Path(compiler).name,
            opt_level=c_opt,
            compile_seconds=seconds,
            runtime=measure_binary(
                reference_binary,
                repeats=repeats,
                warmup=warmup,
                timeout=timeout,
            ),
        )


def _validate_reference_output(measurement: CaseMeasurement) -> None:
    if measurement.runtime is None:
        return
    reference = measurement.references.get("O2") or measurement.references.get("O0")
    if reference is None:
        return
    if measurement.runtime.stdout.strip() != reference.runtime.stdout.strip():
        measurement.error = (
            "Gofra and C reference produced different output: "
            f"'{measurement.runtime.stdout.strip()}' != '{reference.runtime.stdout.strip()}'"
        )


def _tail(text: str, lines: int = 15) -> str:
    return "\n".join(text.strip().splitlines()[-lines:])
