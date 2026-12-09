import sys
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from subprocess import CalledProcessError
from typing import NoReturn

from gofra.cli.output import cli_fatal_abort, cli_message
from libgofra.diagnostics import Diagnostic, FatalError


@contextmanager
def cli_gofra_error_handler(
    *,
    debug_user_friendly_errors: bool = True,
) -> Generator[None, None, NoReturn]:
    """Wrap function to properly emit Gofra internal errors."""
    try:
        yield
    except FatalError as fatal:
        if not debug_user_friendly_errors:
            raise  # re-throw exception due to unfriendly flag set for debugging
        render_cli(fatal.diagnostic)
        return cli_fatal_abort("aborting due to 1 error")
    except CalledProcessError as pe:
        command = " ".join(pe.cmd)  # pyright: ignore[reportAny]
        cli_message(
            "ERROR",
            f"""Command process with cmd: {command} failed with exit code {pe.returncode}""",
        )
        # Propagate exit code from called process
        return sys.exit(pe.returncode)
    except KeyboardInterrupt:
        if debug_user_friendly_errors:
            print()
            cli_message("INFO", "Interrupted by user (Ctrl+C)!")
            return sys.exit(0)
        raise  # re-throw exception due to unfriendly flag set for debugging
    # This is unreachable but error wrapper must fail
    cli_fatal_abort("Bug in a CLI: error handler must has no-return")


_source_cache: dict[Path, list[str]] = {}


def _source_lines(path: Path) -> list[str]:
    if path not in _source_cache:
        try:
            _source_cache[path] = path.read_text(
                encoding="utf-8",
                errors="replace",
            ).splitlines()
        except OSError:
            _source_cache[path] = []
    return _source_cache[path]


def render_cli(d: Diagnostic) -> None:
    print(f"{d.severity.value}[{d.code}]: {d.message}")

    for label in d.labels:
        span = label.span
        assert span.filepath
        lines = _source_lines(Path(span.filepath))
        line_no, col = span.line_number, span.col_number
        text = lines[line_no] if 0 < line_no <= len(lines) else ""
        mark = "^" if label.primary else "-"
        length = max(getattr(span, "length", 1), 1)
        gutter = " " * len(str(line_no))

        print(f"{gutter}--> {span.filepath}:{line_no + 1}:{col + 1}")
        print(f"{gutter} |")
        print(f"{line_no} | {text}")
        print(f"{gutter} | {' ' * (col)}{mark * length} {label.message or ''}".rstrip())

    for note in d.notes:
        print(f"  = note: {note}")
    if d.help:
        print(f"  = help: {d.help}")
    print()
