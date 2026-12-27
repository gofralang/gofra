from dataclasses import dataclass, field


@dataclass
class FormatterConfig:
    """Configuration for the source formatter.

    Controls the layout parameters of `gofra fmt` (indentation and blank
    lines). Spacing between tokens is canonical and is not configurable.
    """

    # Amount of spaces per one indentation level
    indent_width: int = field(default=4)

    # Maximum amount of consecutive blank lines to keep in the output
    # (longer runs of blank lines are collapsed to this amount)
    max_consecutive_blank_lines: int = field(default=1)

    # Align `=` signs of consecutive assignment lines to a common column
    align_consecutive_assignments: bool = field(default=True)

    # Maximum 1-based column of an aligned `=` sign; runs whose target
    # column exceeds this limit are left unaligned
    max_alignment_column: int = field(default=100)
