"""Alignment pass of the formatter: consecutive assignment equalization.

After per-line normalization, runs of consecutive lines that assign (lines
with an `=` at bracket depth zero) get their `=` signs aligned to a common
column — the position of the `=` of the longest left-hand side of the run.

Run boundaries: blank lines and non-assigning code lines break the run;
comment-only lines pass through without breaking it. Runs of less than two
assigning lines are left untouched. The whole run is left unaligned when its
target column exceeds `FormatterConfig.max_alignment_column`.
"""

from dataclasses import dataclass

from libgofra.formatter.config import FormatterConfig


@dataclass(frozen=True, slots=True)
class FormattedLine:
    """One formatted source line with alignment metadata."""

    # Canonical text of the line (normalized spacing and indentation)
    text: str

    # True when the line contains comments only (blank lines are `text == ""`)
    comment_only: bool

    # Zero-based index of the first bracket-depth-zero `=` in `text`,
    # or None when the line does not qualify for alignment
    equals_index: int | None


def align_lines(lines: list[FormattedLine], config: FormatterConfig) -> list[str]:
    """Align consecutive assignment lines and return the final line texts."""
    if not config.align_consecutive_assignments:
        return [line.text for line in lines]

    out: list[str] = []
    run: list[FormattedLine] = []

    def flush() -> None:
        out.extend(_align_run(run, config))
        run.clear()

    for line in lines:
        if line.text == "":
            flush()
            out.append(line.text)
        elif line.comment_only:
            run.append(line)
        elif line.equals_index is None:
            flush()
            out.append(line.text)
        else:
            run.append(line)
    flush()

    return out


def _align_run(run: list[FormattedLine], config: FormatterConfig) -> list[str]:
    """Align the `=` signs of one run of lines (comments pass through)."""
    if not run:
        return []

    equals_indexes = [
        line.equals_index for line in run if line.equals_index is not None
    ]
    if len(equals_indexes) < 2:
        return [line.text for line in run]

    target = max(equals_indexes)
    if target + 1 > config.max_alignment_column:
        return [line.text for line in run]

    padded: list[str] = []
    for line in run:
        if line.equals_index is None:
            padded.append(line.text)
            continue

        text = line.text
        eq = line.equals_index
        padded.append(text[:eq] + " " * (target - eq) + text[eq:])
    return padded
