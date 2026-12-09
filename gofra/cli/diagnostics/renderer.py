import sys
from pathlib import Path
from typing import TextIO

from gofra.cli.diagnostics.colors import AnsiColor, cli_print_colorized
from libgofra.diagnostics import Diagnostic, Label, Severity

_source_cache: dict[Path, list[str]] = {}
_cwd = Path.cwd()

_SEVERITY_COLORS: dict[Severity, str] = {
    Severity.ERROR: AnsiColor.RED,
    Severity.WARNING: AnsiColor.YELLOW,
    Severity.INFO: AnsiColor.CYAN,
    Severity.HINT: AnsiColor.GRAY,
}


def render_diagnostic_to_cli(d: Diagnostic, fd: TextIO = sys.stderr) -> None:
    """Render given diagnostic to CLI with user-friendly style."""
    _render_header(d, fd)

    for label in d.labels:
        _render_label(label, d.severity, fd)

    _render_notes_and_help(d, fd)

    cli_print_colorized("", fd=fd)


def _render_label(label: Label, severity: Severity, fd: TextIO) -> None:
    span = label.span

    # TODO(@kirillzhosul): Consider rewriting token locations, can come from CLI macro
    assert span.filepath, "Span without an filename"

    lines = _read_source_file_lines_cached(Path(span.filepath))

    line_no, col = span.line_number, span.col_number

    text = lines[line_no] if 0 < line_no <= len(lines) else ""

    mark = "^" if label.primary else "-"
    length = max(getattr(span, "length", 1), 1)
    gutter = " " * len(str(line_no))
    color = _SEVERITY_COLORS.get(severity, "")

    cli_print_colorized(
        f"{AnsiColor.BOLD}{AnsiColor.CYAN}{gutter}-->{AnsiColor.RESET} "
        f"{AnsiColor.BOLD}{_filepath_relative(span.filepath)}{AnsiColor.RESET}:"
        f"{line_no + 1}:{col + 1}",
        fd=fd,
    )
    cli_print_colorized(f"{AnsiColor.DIM}{gutter} |{AnsiColor.RESET}", fd=fd)
    cli_print_colorized(f"{AnsiColor.DIM}{line_no}{AnsiColor.RESET} | {text}", fd=fd)
    cli_print_colorized(
        f"{AnsiColor.DIM}{gutter} |{AnsiColor.RESET} "
        f"{' ' * col}{AnsiColor.BOLD}{color}{mark * length}{AnsiColor.RESET} "
        f"{label.message or ''}".rstrip(),
        fd=fd,
    )


def _render_header(d: Diagnostic, fd: TextIO) -> None:
    color = _SEVERITY_COLORS.get(d.severity, "")
    cli_print_colorized(
        f"{AnsiColor.BOLD}{color}{d.severity.value}[{d.code}]{AnsiColor.RESET}: {d.message}",
        fd=fd,
    )


def _render_notes_and_help(d: Diagnostic, fd: TextIO) -> None:
    for note in d.notes:
        cli_print_colorized(
            f"  {AnsiColor.CYAN}= note:{AnsiColor.RESET} {note}",
            fd=fd,
        )
    if d.help:
        cli_print_colorized(
            f"  {AnsiColor.GREEN}= help:{AnsiColor.RESET} {d.help}",
            fd=fd,
        )


def _read_source_file_lines_cached(path: Path) -> list[str]:
    if path not in _source_cache:
        try:
            _source_cache[path] = path.read_text(
                encoding="utf-8",
                errors="replace",
            ).splitlines()
        except OSError:
            _source_cache[path] = []
    return _source_cache[path]


def _filepath_relative(path: Path) -> str:
    try:
        return str(path.relative_to(_cwd))
    except ValueError:
        return str(path)
