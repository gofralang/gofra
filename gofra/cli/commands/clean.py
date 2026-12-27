import sys
from argparse import ArgumentParser, Namespace, _SubParsersAction
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

from gofra.cli.output import cli_message
from libgofra.driver.cache.directory import cleanup_build_cache_directory

DEFAULT_BUILD_DIRECTORY = Path(".build")


@dataclass(slots=True, frozen=True)
class CleanArguments:
    cache_dir: Path
    dry_run: bool
    verbose: bool
    all: bool


def parse_arguments(namespace: Namespace) -> CleanArguments:
    cache_dir = Path(namespace.cache_dir).expanduser().resolve(strict=False)
    return CleanArguments(
        cache_dir=cache_dir,
        dry_run=namespace.dry_run,
        verbose=namespace.verbose,
        all=namespace.all,
    )


def build_parser(subparsers: "_SubParsersAction[ArgumentParser]") -> ArgumentParser:
    parser = subparsers.add_parser(
        "clean",
        help="Remove build cache and artifacts",
        description=(
            "Remove build cache and intermediate artifacts from the build cache "
            "directory (object files, intermediate outputs, dependency cache)."
        ),
        allow_abbrev=False,
    )
    parser.add_argument(
        "--cache",
        metavar="DIR",
        default=DEFAULT_BUILD_DIRECTORY,
        help="Build cache directory to clean (default: %(default)s)",
        dest="cache_dir",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Show what would be removed without actually deleting anything",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        default=False,
        help="Print every removed file/directory",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Also remove final artifacts (executables, dynamic libraries), will SKIP not Gofra related files",
    )
    return parser


def execute(args: CleanArguments) -> NoReturn:
    """Perform clean command goal that cleans build caches."""
    cache_dir = args.cache_dir

    if not cache_dir.exists():
        cli_message("ERROR", f"Nothing to clean: {cache_dir} does not exist")
        sys.exit(1)

    if not cache_dir.is_dir():
        cli_message("ERROR", f"Nothing to clean: {cache_dir} not a directory")
        sys.exit(1)

    result = cleanup_build_cache_directory(
        cache_dir,
        dry_run=args.dry_run,
        all=args.all,
    )

    if args.verbose:
        verb = "Would remove" if args.dry_run else "Removed"
        for path in result.removed:
            cli_message("INFO", f"{verb}: {path}")

    size = _human_size(result.freed_bytes)

    if args.dry_run:
        cli_message(
            "INFO",
            f"Would clean {result.removed_files} file(s) ({size}) in {cache_dir}",
        )
    else:
        cli_message(
            "INFO",
            f"Cleaned {result.removed_files} file(s) ({size}) in {cache_dir}",
        )

    sys.exit(0)


def _human_size(num: int) -> str:
    """Format bytes as a human-readable string (e.g. '12.3 MB')."""
    if num < 1024:
        return f"{num} B"
    value = float(num)
    for unit in ("KB", "MB", "GB", "TB"):
        value /= 1024
        if value < 1024:
            return f"{value:.1f} {unit}"
    return f"{value:.1f} PB"
