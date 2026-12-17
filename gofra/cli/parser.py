from argparse import ArgumentParser

from gofra.cli.commands import clean, lsp, run, targets, version
from gofra.cli.commands.benchmark import command as benchmark
from gofra.cli.commands.build import command as build
from gofra.cli.commands.devel import command as devel
from gofra.cli.commands.dump import dump


def build_root_cli_parser(prog: str) -> ArgumentParser:
    """Get argument parser instance to parse incoming arguments."""
    core_parser = ArgumentParser(
        description="Gofra Toolkit - CLI for working with Gofra programming language",
        add_help=True,
        allow_abbrev=False,
        prog=prog,
    )

    subparsers = core_parser.add_subparsers(
        dest="command",
        title="Commands",
        description="Available commands",
        help="Command to execute",
        required=True,
    )

    version.build_parser(subparsers)
    dump.build_parser(subparsers)

    targets.build_parser(subparsers)

    run.build_parser(subparsers)
    build.build_parser(subparsers)

    benchmark.build_parser(subparsers)

    clean.build_parser(subparsers)
    lsp.build_parser(subparsers)

    devel.build_parser(subparsers)

    return core_parser
