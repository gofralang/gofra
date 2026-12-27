"""Source code formatter for the Gofra programming language.

The formatter is a source-to-source tool working on the token level (not on
the parsed/HIR level): includes and macros are not expanded, comments and
preprocessor directives are preserved. It normalizes indentation and spacing
between tokens, aligns `=` signs of consecutive assignment lines, and keeps
the original line structure of the source (minimal diff), so running it twice
is a no-op (idempotent).
"""

from .config import FormatterConfig
from .layout import format_source

__all__ = [
    "FormatterConfig",
    "format_source",
]
