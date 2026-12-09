import sys
from sys import stderr, stdout
from typing import Literal, NoReturn, TextIO

from gofra.cli.diagnostics.colors import AnsiColor, cli_use_color

type MessageLevel = Literal["INFO", "ERROR", "WARNING", "SUCCESS", "CMD"]


LEVEL_COLORS: dict[MessageLevel, str] = {
    "INFO": AnsiColor.CYAN,
    "ERROR": AnsiColor.RED,
    "WARNING": AnsiColor.YELLOW,
    "SUCCESS": AnsiColor.GREEN,
    "CMD": AnsiColor.GRAY,
}


def cli_message(
    level: MessageLevel,
    text: str,
    *,
    verbose: bool = True,
    fd: TextIO | None = None,
) -> None:
    """Emit an message to CLI user with given level, applying FD according to level."""
    if fd is None:
        fd = stdout if level != "ERROR" else stderr

    if level == "INFO" and not verbose:
        return

    assert fd
    if cli_use_color(fd):
        color = LEVEL_COLORS.get(level, "")
        prefix = f"{AnsiColor.BOLD}{color}[{level}]{AnsiColor.RESET}"
    else:
        prefix = f"[{level}]"

    print(
        f"{prefix} {text}{AnsiColor.RESET}",
        file=fd,
    )


def cli_fatal_abort(text: str) -> NoReturn:
    cli_message(level="ERROR", text=text, verbose=True)
    sys.exit(1)
