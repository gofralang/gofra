from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics.model import Label
from libgofra.diagnostics.spec import DiagnosticSpec
from libgofra.lexer.tokens import TokenLocation

_VALID_FORMATS = ("123", "1_000", "0x1F", "0b1010", "0o777", "1.5", "1.5e10", "1.5e-10")
_HEX_DIGITS = "0123456789abcdef"


@dataclass(frozen=True, slots=True)
class InvalidNumberLiteralError(DiagnosticSpec):
    code = "invalid-number-literal"

    at: TokenLocation
    number_raw: str
    reason: str

    def message(self) -> str:
        return f"invalid number literal '{self.number_raw}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, self.reason, primary=True),)

    def notes(self) -> Sequence[str]:
        return ("valid number formats: " + "  ".join(_VALID_FORMATS),)

    def help(self) -> str | None:
        raw = self.number_raw.lower()
        if raw.startswith("0x"):
            return "hexadecimal digits are 0-9 and a-f"
        if raw.startswith("0b"):
            return "binary digits are only 0 and 1"
        if raw.startswith("0o"):
            return "octal digits are 0-7"
        if raw.endswith("_") or "__" in raw:
            return "use a single underscore between digits, e.g. 1_000"
        return None


@dataclass(frozen=True, slots=True)
class AmbiguousHexadecimalAlphabetError(DiagnosticSpec):
    code = "ambiguous-hexadecimal-alphabet"

    at: TokenLocation
    number_raw: str

    def message(self) -> str:
        return f"invalid hexadecimal number '{self.number_raw}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "contains non-hexadecimal symbols", primary=True),)

    def notes(self) -> Sequence[str]:
        digits = self.number_raw.lower().removeprefix("0x").replace("_", "")
        bad = next((c for c in digits if c not in _HEX_DIGITS), None)
        base = "hexadecimal numbers may only contain 0-9 and a-f"
        return (base, f"first invalid symbol: '{bad}'") if bad else (base,)

    def help(self) -> str | None:
        return "remove or replace the invalid symbols"
