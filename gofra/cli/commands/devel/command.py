import sys
from argparse import ArgumentParser, Namespace, _SubParsersAction
from dataclasses import dataclass
from typing import NoReturn

from gofra.cli.commands.devel.goals import build
from gofra.cli.output import cli_fatal_abort


@dataclass(slots=True, frozen=True)
class DevelArguments:
    raw_namespace: Namespace
    command: str


def parse_arguments(namespace: Namespace) -> DevelArguments:
    return DevelArguments(command=namespace.devel_command, raw_namespace=namespace)


def build_parser(subparsers: "_SubParsersAction[ArgumentParser]") -> ArgumentParser:
    parser = subparsers.add_parser(
        "devel",
        help="Internal compiler development toolkit",
        allow_abbrev=False,
    )
    subparsers = parser.add_subparsers(
        dest="devel_command",
        title="Commands",
        description="Available commands",
        help="Command to execute",
        required=True,
    )

    build.build_parser(subparsers)
    return parser


def execute(args: DevelArguments) -> NoReturn:
    match args.command:
        case "build":
            build.execute(build.parse_arguments(args.raw_namespace))
        case _:
            cli_fatal_abort(f"Unknown devel command: {args.command}")

    return sys.exit(0)
