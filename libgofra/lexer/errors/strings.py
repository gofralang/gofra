from collections.abc import Sequence
from dataclasses import dataclass
from difflib import get_close_matches

from libgofra.diagnostics.model import Label
from libgofra.diagnostics.spec import DiagnosticSpec
from libgofra.lexer.tokens import TokenLocation

_SIMPLE_ESCAPES = (
    "\\n",
    "\\t",
    "\\r",
    "\\0",
    "\\a",
    "\\b",
    "\\f",
    "\\v",
    "\\\\",
    "\\'",
    '\\"',
)
_NUMERIC_ESCAPES = ("\\xNN", "\\uNNNN", "\\UNNNNNNNN", "\\NNN")


@dataclass(frozen=True, slots=True)
class UnclosedStringQuoteError(DiagnosticSpec):
    code = "unclosed-string-quote"

    open_quote_at: TokenLocation

    def message(self) -> str:
        return "unclosed string literal"

    def labels(self) -> Sequence[Label]:
        return (Label(self.open_quote_at, "string literal opened here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("string literals must be closed on the same line",)

    def help(self) -> str | None:
        return 'add the closing `"`; use `\\n` to include a newline'


@dataclass(frozen=True, slots=True)
class InvalidEscapeSequenceError(DiagnosticSpec):
    code = "invalid-escape-sequence"

    at: TokenLocation
    sequence: str

    def message(self) -> str:
        return f"invalid escape sequence '{self.sequence}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "unknown or malformed escape", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "supported escapes: " + " ".join(_SIMPLE_ESCAPES),
            "numeric escapes: " + " ".join(_NUMERIC_ESCAPES),
        )

    def help(self) -> str | None:
        if self.sequence == "\\":
            return "use `\\\\` to write a literal backslash"
        match = get_close_matches(self.sequence, _SIMPLE_ESCAPES, n=1, cutoff=0.5)
        return f"did you mean '{match[0]}'?" if match else None
