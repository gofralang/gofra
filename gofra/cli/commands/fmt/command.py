from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn

from gofra.cli.error_handler import cli_gofra_error_handler
from gofra.cli.output import cli_fatal_abort, cli_message
from libgofra.formatter import FormatterConfig, format_source

if TYPE_CHECKING:
    from argparse import ArgumentParser, Namespace, _SubParsersAction


@dataclass(frozen=True, slots=True)
class FormatArguments:
    """Parsed arguments of the `gofra fmt` command."""

    paths: list[Path]
    write: bool


def parse_arguments(namespace: Namespace) -> FormatArguments:
    """Convert raw CLI namespace into typed fmt arguments."""
    return FormatArguments(
        paths=[
            Path(raw_path).expanduser().resolve(strict=False)
            for raw_path in namespace.paths
        ],
        write=namespace.write,
    )


def build_parser(subparsers: _SubParsersAction[ArgumentParser]) -> ArgumentParser:
    """Register the `fmt` subcommand onto the root CLI parser."""
    parser = subparsers.add_parser(
        "fmt",
        help="Check or format Gofra source code",
        description=(
            "Check that Gofra source code is laid out in the canonical format, "
            "or reformat it in place with --write. By default the command only "
            "checks and exits with a nonzero code when a file would change."
        ),
        allow_abbrev=False,
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help=(
            "Gofra source files or directories to process "
            "(directories are scanned recursively for `.gof` files)"
        ),
    )
    parser.add_argument(
        "--write",
        "-w",
        action="store_true",
        default=False,
        help="Rewrite files in place instead of only checking (default: check)",
    )
    return parser


def execute(args: FormatArguments) -> NoReturn:
    """Perform fmt command goal that checks or reformats Gofra source code."""
    with cli_gofra_error_handler():
        files = _collect_gofra_files(args.paths)
        if not files:
            cli_message("INFO", "No `.gof` files to process")
            return sys.exit(0)

        config = FormatterConfig()
        reformatted: list[Path] = []
        for path in files:
            source = path.read_text(encoding="UTF-8")
            formatted = format_source(source, path=path, config=config)
            if formatted == source:
                continue

            reformatted.append(path)
            if args.write:
                path.write_text(formatted, encoding="UTF-8")

        if args.write:
            for path in reformatted:
                cli_message("INFO", f"Reformatted: {path}")
            cli_message(
                "INFO",
                f"Reformatted {len(reformatted)} file(s) out of {len(files)} checked",
            )
            return sys.exit(0)

        for path in reformatted:
            cli_message("INFO", f"Would reformat: {path}")
        cli_message(
            "INFO",
            f"{len(reformatted)} file(s) would be reformatted, "
            f"{len(files) - len(reformatted)} file(s) already formatted",
        )
        return sys.exit(1 if reformatted else 0)


def _collect_gofra_files(paths: list[Path]) -> list[Path]:
    """Collect `.gof` files from given files and directories (recursively).

    Hidden directories (e.g `.build`, `.git`) are skipped during the
    recursive scan; explicitly passed files are always processed.
    """
    collected: list[Path] = []
    for path in paths:
        if path.is_file():
            collected.append(path)
            continue
        if path.is_dir():
            collected.extend(
                child
                for child in path.rglob("*.gof")
                if child.is_file() and not _is_inside_hidden_directory(child, path)
            )
            continue
        cli_fatal_abort(f"path does not exist: {path}")

    return sorted(set(collected))


def _is_inside_hidden_directory(path: Path, root: Path) -> bool:
    """Check that path resides in a hidden (dot-prefixed) directory under root."""
    return any(part.startswith(".") for part in path.relative_to(root).parts)
