from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics.model import Label
from libgofra.diagnostics.spec import DiagnosticSpec
from libgofra.lexer.tokens import TokenLocation

_ONE_SYMBOL_NOTE = "a character literal must contain exactly one symbol"


@dataclass(frozen=True, slots=True)
class EmptyCharacterLiteralError(DiagnosticSpec):
    code = "empty-character-literal"

    open_quote_at: TokenLocation

    def message(self) -> str:
        return "empty character literal"

    def labels(self) -> Sequence[Label]:
        return (Label(self.open_quote_at, "expected a character here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (_ONE_SYMBOL_NOTE,)

    def help(self) -> str | None:
        return "add a character between the quotes"


@dataclass(frozen=True, slots=True)
class ExcessiveCharacterLengthError(DiagnosticSpec):
    code = "excessive-character-length"

    open_quote_at: TokenLocation
    excess_by_count: int

    def message(self) -> str:
        return "character literal contains more than one symbol"

    def labels(self) -> Sequence[Label]:
        return (Label(self.open_quote_at, "expected a single symbol", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            f"found {self.excess_by_count} symbols",
            "an escape sequence counts as one symbol",
        )

    def help(self) -> str | None:
        return "use a string literal (double quotes) if you need several symbols"


@dataclass(frozen=True, slots=True)
class UnclosedCharacterQuoteError(DiagnosticSpec):
    code = "unclosed-character-quote"

    open_quote_at: TokenLocation

    def message(self) -> str:
        return "unclosed character literal"

    def labels(self) -> Sequence[Label]:
        return (
            Label(self.open_quote_at, "character literal opened here", primary=True),
        )

    def notes(self) -> Sequence[str]:
        return ("character literals must be closed on the same line",)

    def help(self) -> str | None:
        return "add the closing `'`; use a string literal for several symbols"
