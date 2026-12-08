import subprocess
import sys
from argparse import ArgumentParser, Namespace, _SubParsersAction
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from platform import system
from typing import NoReturn

from gofra.cli.output import cli_message


@dataclass(slots=True, frozen=True)
class BuildDevelReleaseArguments:
    devel_command: str
    root: Path

    lib_path: Path
    distribution_lib_path: Path

    cleanup_distribution_lib: bool


def parse_arguments(namespace: Namespace) -> BuildDevelReleaseArguments:
    return BuildDevelReleaseArguments(
        devel_command=namespace.devel_command,
        root=Path(namespace.root),
        lib_path=Path(namespace.lib_path),
        distribution_lib_path=Path(namespace.distribution_lib_path),
        cleanup_distribution_lib=bool(namespace.cleanup_distribution_lib),
    )


def build_parser(subparsers: "_SubParsersAction[ArgumentParser]") -> ArgumentParser:
    parser = subparsers.add_parser(
        "build",
        help="Build release of the compiler itself",
        description="Build and package release of the compiler via Poetry",
        allow_abbrev=False,
    )

    parser.add_argument(
        "--root",
        default=".",
        required=False,
        dest="root",
        help="Path to the compiler source code distribution",
    )
    parser.add_argument(
        "--lib_path",
        default="./lib",
        required=False,
        dest="lib_path",
        help="Path to the standard library relative to the root",
    )
    parser.add_argument(
        "--dist_lib_path",
        default="./gofra/_distlib",
        required=False,
        dest="distribution_lib_path",
        help="Path to the distribution (release package) standard library relative to the root. Defaults to './gofra/_distlib'",
    )
    parser.add_argument(
        "--cleanup_dist_lib",
        action="store_true",
        default=False,
        required=False,
        dest="cleanup_distribution_lib",
        help="Path to the distribution (release package) standard library relative to the root. Defaults to './gofra/_distlib'",
    )
    return parser


def execute(args: BuildDevelReleaseArguments) -> NoReturn:
    def exec(*cmd: str | Path) -> str:  # noqa: A001
        cli_message("CMD", " ".join(map(str, cmd)))

        return subprocess.check_output(list(map(str, cmd)), text=True)

    assert system() in ("Darwin", "Linux")

    cli_message("INFO", "Copying library distribution...")
    exec("cp", "-r", args.root / args.lib_path, args.distribution_lib_path)

    cli_message("INFO", "Fullfilling build info...")

    commit = exec("git", "rev-parse", "--short", "HEAD").strip()
    branch = exec("git", "branch", "--show-current").strip()
    date = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    build_info_path = args.root / Path("libgofra/_build_info.py")
    build_info_path.write_text(
        f'__commit__ = "{commit}"\n__build_date__ = "{date}"\n__branch__ = "{branch}"\n',
    )

    cli_message("INFO", "Building Poetry distribution...")
    exec("poetry", "build")

    if args.cleanup_distribution_lib:
        cli_message("INFO", "Cleaning up...")

        exec(
            "find",
            args.distribution_lib_path,
            "-name",
            "*.gof",
            "-type",
            "f",
            "-delete",
        )
        exec("find", args.distribution_lib_path, "-type", "d", "-delete")

    cli_message("SUCCESS", "Built!")
    return sys.exit(0)
