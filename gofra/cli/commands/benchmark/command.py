"""The `gofra benchmark` command - measure compiler and runtime performance."""

from __future__ import annotations

import sys
from argparse import ArgumentTypeError
from pathlib import Path
from tempfile import mkdtemp
from typing import TYPE_CHECKING, NoReturn

from gofra.cli.error_handler import cli_gofra_error_handler
from gofra.cli.output import cli_message
from libgofra.optimizer.config import OptLevel
from libgofra.preprocessor.include.distribution import (
    infer_distribution_library_paths,
)
from libgofra.targets.infer_host import infer_host_target_triplet

from .arguments import (
    DEFAULT_REPEATS,
    DEFAULT_TIMEOUT_SECONDS,
    DEFAULT_WARMUP,
    BenchmarkArguments,
)
from .measure import find_c_compiler, measure_case
from .report import (
    ReportMetadata,
    render_report,
)
from .suite import builtin_suite_path, load_suite

if TYPE_CHECKING:
    from argparse import ArgumentParser, _SubParsersAction

    from .types import BenchmarkCase, CaseMeasurement

QUICK_REPEATS = 3
QUICK_WARMUP = 1


def _parse_opt_levels(raw: str) -> list[OptLevel]:
    levels: list[OptLevel] = []
    for raw_name in raw.split(","):
        name = raw_name.strip()
        if not name:
            continue
        try:
            levels.append(OptLevel(name))
        except ValueError:
            choices = ", ".join(level.value for level in OptLevel)
            msg = f"unknown optimization level '{name}' (choices: {choices})"
            raise ArgumentTypeError(msg) from None
    if not levels:
        msg = "at least one optimization level is required"
        raise ArgumentTypeError(msg)
    return levels


def build_parser(subparsers: _SubParsersAction[ArgumentParser]) -> ArgumentParser:
    """Build the parser of the `benchmark` command."""
    parser = subparsers.add_parser(
        "benchmark",
        help="Benchmark the compiler and generated code",
        description=(
            "Compile benchmark cases with the Gofra toolchain, measure compile "
            "stages and runtime, and optionally compare against C references"
        ),
        allow_abbrev=False,
    )

    parser.add_argument(
        "--suite",
        type=str,
        default=None,
        help="Path to a benchmark suite manifest (TOML) or its directory",
    )
    parser.add_argument(
        "--opt-levels",
        type=_parse_opt_levels,
        default="none,general",
        dest="opt_levels",
        metavar="LEVELS",
        help="Comma-separated Gofra optimization levels to measure: none, general, all (default: none,general)",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=None,
        help=f"Runtime measurement repeats (default: {DEFAULT_REPEATS}, case-specific or {QUICK_REPEATS} with --quick)",
    )
    parser.add_argument(
        "--warmup",
        type=int,
        default=None,
        help=f"Warmup executions before measurement (default: {DEFAULT_WARMUP}, {QUICK_WARMUP} with --quick)",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Quick run with small workload sizes and fewer repeats (suitable for CI)",
    )
    parser.add_argument(
        "--format",
        choices=("table", "json"),
        default="table",
        help="Report format written to stdout or --output (default: table)",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default=None,
        help="Write the report to a file instead of stdout",
    )
    parser.add_argument(
        "--compare",
        type=str,
        default=None,
        help="Compare results against a previously generated JSON report",
    )
    parser.add_argument(
        "--no-reference",
        action="store_true",
        help="Do not build and measure C reference implementations",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"Timeout in seconds for a single compilation or execution (default: {DEFAULT_TIMEOUT_SECONDS:.0f})",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Display progress and per-stage timings",
    )
    return parser


def execute(args: BenchmarkArguments) -> NoReturn:
    """Run the benchmark command."""
    wrapper = cli_gofra_error_handler(debug_user_friendly_errors=True)
    with wrapper:
        sys.exit(_run_benchmarks(args))


def _run_benchmarks(args: BenchmarkArguments) -> int:
    workdir = Path(mkdtemp(prefix="gofra-benchmark-"))
    return _run_benchmarks_in_workdir(args, workdir)


def _run_benchmarks_in_workdir(args: BenchmarkArguments, workdir: Path) -> int:
    cases = _resolve_cases(args)
    repeats_default = QUICK_REPEATS if args.quick else DEFAULT_REPEATS
    warmup_default = QUICK_WARMUP if args.quick else DEFAULT_WARMUP
    include_paths = _resolve_include_paths()

    measurements: list[CaseMeasurement] = []
    for case in cases:
        defines = {**case.defines, **(case.quick_defines if args.quick else {})}
        repeats = (
            args.repeats
            if args.repeats is not None
            else (QUICK_REPEATS if args.quick else (case.repeats or repeats_default))
        )
        warmup = args.warmup if args.warmup is not None else warmup_default

        for opt_level in args.opt_levels:
            if args.verbose:
                cli_message(
                    "INFO",
                    f"Benchmarking '{case.name}' at -O {opt_level.value} "
                    f"(repeats={repeats}, warmup={warmup})...",
                    fd=sys.stderr,
                )
            measurements.append(
                measure_case(
                    case,
                    opt_level=opt_level,
                    repeats=repeats,
                    warmup=warmup,
                    timeout=args.timeout,
                    include_paths=include_paths,
                    defines=defines,
                    workdir=workdir,
                    enable_reference=args.enable_reference,
                ),
            )

    metadata = ReportMetadata(
        host=infer_host_target_triplet() or "unknown",
        reference_compiler=(
            Path(compiler).name
            if args.enable_reference and (compiler := find_c_compiler())
            else None
        ),
    )
    report = render_report(measurements, metadata, args.report_format)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        cli_message("INFO", f"Report written to {args.output}", fd=sys.stderr)
    else:
        print(report, end="")

    if args.verbose:
        _display_stages(measurements)

    exit_code = 0
    if any(measurement.error for measurement in measurements):
        exit_code = 1
        cli_message("ERROR", "Some benchmark cases failed, see report for details")

    return exit_code


def _resolve_cases(args: BenchmarkArguments) -> list[BenchmarkCase]:
    suite_path = args.suite or builtin_suite_path()
    if args.suite is not None and suite_path.is_dir():
        suite_path = suite_path / "suite.toml"
    return load_suite(suite_path)


def _resolve_include_paths() -> list[Path]:
    # Prefer the locally checked out library over the packaged distribution copy.
    paths = infer_distribution_library_paths()
    return [path for path in reversed(paths) if path.exists()]


def _display_stages(measurements: list[CaseMeasurement]) -> None:
    for measurement in measurements:
        if measurement.compile is None:
            continue
        cli_message(
            "INFO",
            f"Stage timings for '{measurement.case.name}' -O {measurement.opt_level.value}:",
            fd=sys.stderr,
        )
        for stage, seconds in measurement.compile.stages.items():
            cli_message("INFO", f"  {stage}: {seconds:.3f}s", fd=sys.stderr)
