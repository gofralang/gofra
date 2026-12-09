"""ANSI color palette and color-detection helper for the CLI."""

import os
import re
import sys
from typing import TextIO

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


class AnsiColor:
    RED = "\033[91m"
    GREEN = "\033[92m"
    RESET = "\033[0m"
    MAGENTA = "\033[95m"
    YELLOW = "\033[93m"
    CYAN = "\033[96m"
    GRAY = "\033[90m"
    BOLD = "\033[1m"
    DIM = "\033[2m"


def cli_use_color(fd: TextIO) -> bool:
    """Check should we use colors on given file descriptor."""
    return fd.isatty() and "NO_COLOR" not in os.environ


def cli_print_colorized(text: str, *, fd: TextIO = sys.stdout) -> None:
    """Print `text` to `fd`, keeping colors only if `fd` supports them.

    If colors are not supported (not a TTY, or `NO_COLOR` is set), ANSI
    escape sequences are stripped so the output stays readable in files and
    in CI logs.
    """
    text = text if cli_use_color(fd) else _strip_ansi(text)
    print(text, file=fd)


def _strip_ansi(text: str) -> str:
    """Remove ANSI escape sequences (colors, bold, etc.) from the text."""
    return _ANSI_RE.sub("", text)
