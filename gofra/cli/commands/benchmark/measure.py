"""Measurement of benchmark cases: compile time, runtime and C references."""

from __future__ import annotations

import re
import subprocess
import sys
from os import environ
from pathlib import Path
from shutil import which
from statistics import mean, median, pstdev
from time import perf_counter_ns

from libgofra.exceptions import GofraError

from .types import (
    BenchmarkCase,
    CaseMeasurement,
    CompileMeasurement,
    ReferenceMeasurement,
    RuntimeMeasurement,
    TimingStats,
)

NANOS_TO_SECONDS = 1_000_000_000
STAGE_TIMING_PATTERN = re.compile(r"\[INFO\] (?P<stage>.+?) took (?P<seconds>[0-9.]+)s")
C_REFERENCE_OPT_LEVELS = ("O0",)
C_COMPILER_CANDIDATES = ("clang", "cc", "gcc")


class BenchmarkMeasurementError(GofraError):
    """Raised when a benchmark case cannot be compiled or executed."""

    def __init__(self, text: str) -> None:
        self.text = text
        super().__init__(text)

    def __repr__(self) -> str:
        return self.text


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
    opt_level: int,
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
    except (BenchmarkMeasurementError, subprocess.TimeoutExpired, OSError) as e:
        measurement.error = str(e)
    return measurement


def compile_case(  # noqa: PLR0913
    case: BenchmarkCase,
    *,
    opt_level: int,
    include_paths: list[Path],
    defines: dict[str, str],
    workdir: Path,
    timeout: float,
) -> CompileMeasurement:
    """Compile a case with the Gofra CLI and measure wall-clock time and stages."""
    binary = workdir / f"{case.name}-O{opt_level}"
    cache = workdir / "cache"

    command = [
        *gofra_command_line(),
        "build",
        str(case.source),
        f"-O{opt_level}",
        "-o",
        str(binary),
        "-cd",
        str(cache),
        "-dc",
        "--linker-profile",
        "production",
        "-v",
    ]
    for include in include_paths:
        command += ["-i", str(include)]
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
        msg = (
            f"Gofra compilation of '{case.name}' (O{opt_level}) failed with exit code "
            f"{process.returncode}:\n{_tail(process.stdout)}\n{_tail(process.stderr)}"
        )
        raise BenchmarkMeasurementError(msg)
    if not binary.exists():
        msg = (
            f"Gofra compilation of '{case.name}' (O{opt_level}) "
            f"produced no binary at {binary}"
        )
        raise BenchmarkMeasurementError(msg)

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
        msg = "No timing samples were collected"
        raise BenchmarkMeasurementError(msg)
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
        msg = (
            f"Benchmark binary '{binary.name}' failed with exit code "
            f"{process.returncode}:\n{_tail(process.stderr)}"
        )
        raise BenchmarkMeasurementError(msg)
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
            msg = (
                f"C reference compilation of '{case.name}' ({c_opt}) failed:\n"
                f"{_tail(process.stderr)}"
            )
            raise BenchmarkMeasurementError(msg)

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
