import sys
from argparse import ArgumentParser, Namespace, _SubParsersAction
from dataclasses import dataclass
from typing import Literal, NoReturn, assert_never

from gofra.cli.commands.build import groups
from gofra.cli.commands.build.arguments import BuildArguments
from gofra.cli.commands.build.parser import parse_cli_arguments
from gofra.cli.commands.dump.dumpers.cfg import cli_dump_cfg
from gofra.cli.commands.dump.dumpers.cg import cli_dump_cg
from gofra.cli.commands.dump.dumpers.hir import cli_dump_hir
from gofra.cli.commands.dump.dumpers.preprocessor import cli_dump_preprocessor
from gofra.cli.error_handler import cli_gofra_error_handler


@dataclass(frozen=True)
class DumpArguments:
    parent: BuildArguments
    what: Literal[
        "cfg",
        "hir",
        "cg",
        "preprocessor",
    ]


def parse_arguments(namespace: Namespace) -> DumpArguments:
    return DumpArguments(
        parent=parse_cli_arguments(namespace),
        what=namespace.what,
    )


def build_parser(subparsers: "_SubParsersAction[ArgumentParser]") -> ArgumentParser:
    parser = subparsers.add_parser(
        "dump",
        help="Dump compiler IR (CFG, CG, HIR, ...)",
        description="Dump internal representations (CFG, CG, HIR, ...) while compiling source files",
        allow_abbrev=False,
    )

    parser.add_argument(
        "source_file",
        help="Input source code file in Gofra to process (`.gof` files)",
    )

    parser.add_argument(
        "--what",
        required=True,
        choices=["hir", "cfg", "cg", "preprocessor"],
        help="What to dump",
    )

    groups.add_target_group(parser)
    groups.add_output_group(parser)
    groups.add_logging_group(parser)
    groups.add_lint_group(parser)

    groups.add_features_group(parser)

    groups.add_debug_group(parser)
    groups.add_preprocessor_group(parser)
    groups.add_cache_group(parser)
    groups.add_linker_group(parser)
    groups.add_optimizer_group(parser)
    groups.add_toolchain_debug_group(parser)
    groups.add_codegen_group(parser)
    groups.add_additional_group(parser)
    return parser


def execute(args: DumpArguments) -> NoReturn:
    wrapper = cli_gofra_error_handler(
        debug_user_friendly_errors=args.parent.cli_debug_user_friendly_errors,
    )

    with wrapper:
        # Wrap goal into error handler as in unwraps errors into user-friendly ones (except internal ones as bugs)
        try:
            match args.what:
                case "cfg":
                    return cli_dump_cfg(args.parent)
                case "cg":
                    return cli_dump_cg(args.parent)
                case "hir":
                    return cli_dump_hir(args.parent)
                case "preprocessor":
                    return cli_dump_preprocessor(args.parent)
                case _:
                    assert_never(args.what)
        except SystemExit as e:
            if e.code != 0:
                return sys.exit(e.code)
    return sys.exit(1)
