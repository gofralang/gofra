import sys
from argparse import ArgumentParser, Namespace, _SubParsersAction
from dataclasses import dataclass
from typing import NoReturn

from gofra.cli.commands.build.arguments import BuildArguments, BuildOutputFormat
from gofra.cli.commands.build.command import cli_perform_compile_goal
from gofra.cli.commands.build.parser import parse_cli_arguments
from gofra.cli.commands.common import add_common_compiler_groups
from gofra.cli.driver_diag import CliDiagnosticSink
from gofra.cli.error_handler import cli_gofra_error_handler
from gofra.cli.is_segmentation_fault import is_segmentation_fault
from gofra.cli.output import cli_fatal_abort, cli_message
from gofra.execution import execute_native_binary_executable
from libgofra.targets.infer_host import infer_host_target
from libgofra.targets.target import Target


@dataclass(frozen=True)
class RunArguments:
    parent: BuildArguments
    propagate_execute_child_exit_code: bool
    executable_args: list[str]


def parse_arguments(namespace: Namespace) -> RunArguments:
    return RunArguments(
        parent=parse_cli_arguments(namespace),
        propagate_execute_child_exit_code=bool(
            namespace.propagate_execute_child_exit_code,
        ),
        executable_args=list(namespace.executable_args),
    )


def build_parser(subparsers: "_SubParsersAction[ArgumentParser]") -> ArgumentParser:
    parser = subparsers.add_parser(
        "run",
        help="Compile and run a program",
        description="Compile and run Gofra source files",
        allow_abbrev=False,
    )

    parser.add_argument(
        "source_file",
        metavar="<FILE>",
        help="Source file (`.gof` / `.gf`)",
    )

    parser.add_argument(
        "--propagate-execute-child-exit-code",
        "--prop-child-ec",
        required=False,
        action="store_true",
        help="If specified, will propagate exit status of child to parent compiler process",
    )

    add_common_compiler_groups(parser, add_emit_argument=False)
    _split_program_args(parser)
    return parser


def _split_program_args(parser: ArgumentParser) -> None:
    """Pass everything after `--` to the program, untouched by argparse."""
    parse = parser.parse_known_args

    def parse_known_args(
        args: list[str] | None = None,
        namespace: Namespace | None = None,
    ) -> tuple[Namespace | None, list[str]]:
        args = list(sys.argv[1:] if args is None else args)
        program_args: list[str] = []
        if "--" in args:
            index = args.index("--")
            args, program_args = args[:index], args[index + 1 :]
        namespace, extra = parse(args, namespace)
        namespace.executable_args = program_args  # pyright: ignore[reportOptionalMemberAccess]
        return namespace, extra

    parser.parse_known_args = parse_known_args  # pyright: ignore[reportAttributeAccessIssue]


def execute(args: RunArguments) -> NoReturn:  # noqa: RET503
    wrapper = cli_gofra_error_handler(
        debug_user_friendly_errors=args.parent.cli_debug_user_friendly_errors,
    )

    with wrapper:
        # Wrap goal into error handler as in unwraps errors into user-friendly ones (except internal ones as bugs)
        try:
            cli_perform_compile_goal(args.parent)
        except SystemExit as e:
            if e.code != 0:
                return sys.exit(e.code)
        _execute_after_compilation(args)


def _can_run_native_on_host(target: Target) -> bool:
    host = infer_host_target()
    if host is None:
        return False
    if target.operating_system != host.operating_system:
        return False

    if target.architecture == host.architecture:
        return True

    if (  # noqa: SIM103
        host.operating_system == "Darwin"
        and host.architecture == "ARM64"
        and target.architecture == "AMD64"
    ):
        # Exclussion for Rosetta
        return True

    return False


def _execute_after_compilation(args: RunArguments) -> NoReturn:
    """Run executable after compilation if user requested."""
    if args.parent.output_format != BuildOutputFormat.EXECUTABLE:
        return cli_fatal_abort(
            text="Cannot execute after compilation due to output format is not set to an executable!",
        )

    host_compliance = _can_run_native_on_host(args.parent.config.target)
    if not host_compliance:
        cli_fatal_abort(
            "Target differs from host target, cannot execute on current host without emulation layer, please execute on your own!\nFile was compiled, please remove execute flag!",
        )

    cli_message(
        "INFO",
        "Trying to execute compiled file due to execute flag...",
        verbose=args.parent.verbose,
    )

    d_diag = CliDiagnosticSink(
        verbose=args.parent.verbose,
        show_commands=args.parent.show_commands,
    )
    with d_diag.timer("Execution"):
        try:
            process = execute_native_binary_executable(
                args.parent.output_filepath,
                args=args.executable_args,
            )
            d_diag.command(process.args)
            exit_code = process.returncode
        except KeyboardInterrupt:
            if not args.parent.cli_debug_user_friendly_errors:
                raise
            cli_message("WARNING", "Execution was interrupted by user!")
            sys.exit(0)
        _log_child_exit_code(args.parent, exit_code)
        if args.propagate_execute_child_exit_code:
            sys.exit(exit_code)
    return sys.exit(0)


def _log_child_exit_code(args: BuildArguments, exit_code: int) -> None:
    if exit_code == 0:
        return cli_message(
            "INFO",
            f"Program finished with exit code {exit_code}!",
            verbose=args.verbose,
        )

    if is_segmentation_fault(exit_code):
        return cli_message(
            "ERROR",
            f"Program finished with segmentation fault exit code (SIGSEGV, {exit_code})!",
        )

    return cli_message(
        "ERROR",
        f"Program finished with fail exit code {exit_code}!",
        verbose=args.verbose,
    )
