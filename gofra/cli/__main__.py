"""Entry point for toolchain CLI."""

from __future__ import annotations

from gofra.cli.commands import clean, lsp, run, targets, version
from gofra.cli.commands.benchmark import command as benchmark
from gofra.cli.commands.benchmark.arguments import (
    parse_arguments as parse_benchmark_arguments,
)
from gofra.cli.commands.build import command as build
from gofra.cli.commands.devel import command as devel
from gofra.cli.commands.dump import dump
from gofra.cli.commands.fmt import command as fmt
from gofra.executable import cli_get_executable_program, warn_on_improper_installation

from .parser import build_root_cli_parser


def cli_entry_point() -> None:
    """CLI main entry."""
    prog = cli_get_executable_program()
    warn_on_improper_installation(prog)

    parser = build_root_cli_parser(prog)
    raw_args = parser.parse_args()

    match raw_args.command:
        case "version":
            version.execute(version.parse_arguments(raw_args))
        case "clean":
            clean.execute(clean.parse_arguments(raw_args))
        case "fmt":
            fmt.execute(fmt.parse_arguments(raw_args))
        case "build":
            build.execute(build.parse_arguments(raw_args))
        case "run":
            run.execute(run.parse_arguments(raw_args))
        case "benchmark":
            benchmark.execute(parse_benchmark_arguments(raw_args))
        case "targets":
            targets.execute(targets.parse_arguments(raw_args))
        case "devel":
            devel.execute(devel.parse_arguments(raw_args))
        case "dump":
            dump.execute(dump.parse_arguments(raw_args))
        case "lsp":
            lsp.execute(lsp.parse_arguments(raw_args))


if __name__ == "__main__":
    cli_entry_point()
