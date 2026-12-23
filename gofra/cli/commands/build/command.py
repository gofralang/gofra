from __future__ import annotations

import sys
from time import perf_counter_ns
from typing import TYPE_CHECKING, NoReturn

from gofra.cli.commands.build.arguments import BuildOutputFormat
from gofra.cli.commands.common import add_common_compiler_groups
from gofra.cli.diagnostics.renderer import render_diagnostic_to_cli
from gofra.cli.driver_diag import CliDiagnosticSink
from gofra.cli.error_handler import cli_gofra_error_handler
from gofra.cli.output import cli_fatal_abort, cli_message
from libgofra.driver.artifact import ExecutableArtifact
from libgofra.driver.cache.directory import prepare_build_cache_directory
from libgofra.driver.driver import Driver
from libgofra.driver.permissions import apply_file_executable_permissions

from .arguments import BuildArguments
from .parser import parse_cli_arguments

if TYPE_CHECKING:
    from argparse import ArgumentParser, Namespace, _SubParsersAction

    from gofra.cli.commands.build.arguments import BuildArguments


def parse_arguments(namespace: Namespace) -> BuildArguments:
    return parse_cli_arguments(namespace)


def build_parser(subparsers: _SubParsersAction[ArgumentParser]) -> ArgumentParser:
    parser = subparsers.add_parser(
        "build",
        help="Compile a source file",
        usage="gofra build <file> [OPTIONS]",
        description="Compile a Gofra source file",
        allow_abbrev=False,
    )

    parser.add_argument(
        "source_file",
        metavar="<FILE>",
        help="Source file (`.gof` / `.gf`)",
    )

    add_common_compiler_groups(parser, add_emit_argument=True)

    return parser


def execute(args: BuildArguments) -> NoReturn:
    wrapper = cli_gofra_error_handler(
        debug_user_friendly_errors=args.cli_debug_user_friendly_errors,
    )

    with wrapper:
        # Wrap goal into error handler as in unwraps errors into user-friendly ones (except internal ones as bugs)
        start = perf_counter_ns()
        try:
            return cli_perform_compile_goal(args)
        except SystemExit as e:
            end = perf_counter_ns()
            time_taken = (end - start) / 1_000_000_000
            cli_message(
                "INFO",
                f"Performing an goal took {time_taken:.2f} seconds!",
                verbose=args.verbose,
            )
            sys.exit(e.code)


def cli_perform_compile_goal(args: BuildArguments) -> NoReturn:
    """Process full toolchain onto input source files."""
    prepare_build_cache_directory(args.config.cache.build_cache_dir)

    # Actually this can be skipped if we identify that some modules does not needs rebuild
    # We may skip this part also if identify that final build artifact is not needs rebuild
    # e.g if dependant object files is already linked against this artifact (modify time, hash)
    sink = CliDiagnosticSink(
        verbose=args.verbose,
        show_commands=args.show_commands,
    )

    driver = Driver(
        request=args.to_compilation_request(),
        sink=sink,
    )
    artifact = driver.run()

    if artifact.diagnostics:
        for d in artifact.diagnostics:
            render_diagnostic_to_cli(d)
        if artifact.diagnostics.has_errors:
            return cli_fatal_abort(
                f"aborting due to {len(artifact.diagnostics.errors)} error(s)",
            )
    if isinstance(artifact, ExecutableArtifact):
        apply_file_executable_permissions(args.output_filepath)

    if args.output_format == BuildOutputFormat.OBJECT:
        driver.layout.root_object.replace(args.output_filepath)
    elif args.output_format == BuildOutputFormat.ASSEMBLY:
        driver.layout.root_assembly.replace(args.output_filepath)

    cli_message(
        level="INFO",
        text=f"Compiled input file down to {args.output_format.name} `{args.output_filepath.name}`!",
        verbose=args.verbose,
    )

    return sys.exit(0)
