import sys
from argparse import ArgumentParser, Namespace, _SubParsersAction
from dataclasses import dataclass
from typing import Literal, NoReturn, assert_never

from gofra.cli.commands.build.arguments import BuildArguments
from gofra.cli.commands.build.parser import parse_cli_arguments
from gofra.cli.commands.common import add_common_compiler_groups
from gofra.cli.commands.dump.dumpers.cfg import cli_dump_cfg
from gofra.cli.commands.dump.dumpers.cg import cli_dump_cg
from gofra.cli.commands.dump.dumpers.config import cli_dump_config
from gofra.cli.commands.dump.dumpers.hir import cli_dump_hir
from gofra.cli.commands.dump.dumpers.preprocessor import cli_dump_preprocessor
from gofra.cli.commands.dump.dumpers.tokens import cli_dump_tokens
from gofra.cli.error_handler import cli_gofra_error_handler


@dataclass(frozen=True)
class DumpArguments:
    parent: BuildArguments
    what: Literal[
        "cfg",
        "hir",
        "cg",
        "preprocessor",
        "tokens",
        "config",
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
        choices=["hir", "cfg", "cg", "preprocessor", "config", "tokens"],
        help="What to dump",
    )

    add_common_compiler_groups(parser, add_emit_argument=False)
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
                case "tokens":
                    return cli_dump_tokens(args.parent)
                case "config":
                    return cli_dump_config(args.parent)
                case "tokens":
                    return cli_dump_tokens(args.parent)
                case _:
                    assert_never(args.what)
        except SystemExit as e:
            return sys.exit(e.code)
    return sys.exit(1)
