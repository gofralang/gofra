from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ElseWithoutIfError(DiagnosticSpec):
    code = "else-without-if"

    at: TokenLocation

    def message(self) -> str:
        return "'else' without an 'if'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'else' used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("'else' can only follow an 'if' block",)

    def help(self) -> str | None:
        return "place the 'else' immediately after an 'if' block"
