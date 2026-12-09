import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import get_close_matches

from libgofra.diagnostics.model import Label
from libgofra.diagnostics.spec import DiagnosticSpec
from libgofra.lexer.tokens import TokenLocation

_KNOWN_DIRECTIVES = ("#define", "#undef", "#include", "#ifdef", "#ifndef", "#endif")

_LOOKALIKES = {
    "\u201c": 'curly quote; use a straight double quote `"`',
    "\u201d": 'curly quote; use a straight double quote `"`',
    "\u2018": "curly quote; use a straight single quote `'`",
    "\u2019": "curly quote; use a straight single quote `'`",
    "\u00a0": "non-breaking space; use a regular space",
}


@dataclass(frozen=True, slots=True)
class UnknownSymbolError(DiagnosticSpec):
    code = "unknown-symbol"

    at: TokenLocation
    symbol: str

    def message(self) -> str:
        return f"unknown symbol '{self.symbol}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "not known to the language", primary=True),)

    def notes(self) -> Sequence[str]:
        if len(self.symbol) != 1:
            return ()
        name = unicodedata.name(self.symbol, "unnamed character")
        return (f"U+{ord(self.symbol):04X} {name}",)

    def help(self) -> str | None:
        return _LOOKALIKES.get(self.symbol)


@dataclass(frozen=True, slots=True)
class UnknownPreprocessorDirectiveError(DiagnosticSpec):
    code = "unknown-preprocessor-directive"

    at: TokenLocation
    directive: str

    def message(self) -> str:
        return f"unknown preprocessor directive '{self.directive}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "unknown directive", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("known directives: " + " ".join(_KNOWN_DIRECTIVES),)

    def help(self) -> str | None:
        name = (
            self.directive if self.directive.startswith("#") else f"#{self.directive}"
        )
        match = get_close_matches(name, _KNOWN_DIRECTIVES, n=1)
        return f"did you mean '{match[0]}'?" if match else None
