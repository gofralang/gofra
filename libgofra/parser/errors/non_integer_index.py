from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types import Type


@dataclass(frozen=True, slots=True)
class NonIntegerIndexError(DiagnosticSpec):
    code = "non-integer-index"

    t: Type
    at: TokenLocation

    def message(self) -> str:
        return f"index must be an integer, got '{self.t}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"type is '{self.t}'", primary=True),)

    def help(self) -> str | None:
        return "use an integer expression as the index, or cast the value to an integer type"
