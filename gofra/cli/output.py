import os
import sys
from sys import stderr, stdout
from typing import Literal, NoReturn, TextIO

type MessageLevel = Literal["INFO", "ERROR", "WARNING", "SUCCESS", "CMD"]


class CLIColor:
    RED = "\033[91m"
    GREEN = "\033[92m"
    RESET = "\033[0m"
    MAGENTA = "\033[95m"
    YELLOW = "\033[93m"
    CYAN = "\033[96m"
    GRAY = "\033[90m"

    BOLD = "\033[1m"
    DIM = "\033[2m"


LEVEL_COLORS: dict[MessageLevel, str] = {
    "INFO": CLIColor.CYAN,
    "ERROR": CLIColor.RED,
    "WARNING": CLIColor.YELLOW,
    "SUCCESS": CLIColor.GREEN,
    "CMD": CLIColor.GRAY,
}


def _use_color(fd: TextIO) -> bool:
    return fd.isatty() and "NO_COLOR" not in os.environ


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
    if _use_color(fd):
        color = LEVEL_COLORS.get(level, "")
        prefix = f"{CLIColor.BOLD}{color}[{level}]{CLIColor.RESET}"
    else:
        prefix = f"[{level}]"

    print(
        f"{prefix} {text}{CLIColor.RESET}",
        file=fd,
    )


def cli_fatal_abort(text: str) -> NoReturn:
    cli_message(level="ERROR", text=text, verbose=True)
    sys.exit(1)


def cli_linter_warning(text: str, *, verbose: bool = True) -> None:
    """Wrap `cli_message` for easy grep-ing for warnings emitted for user."""
    return cli_message("WARNING", text, verbose=verbose)
