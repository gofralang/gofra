from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ElseWithoutContextError(DiagnosticSpec):
    code = "else-without-context"

    at: TokenLocation

    def message(self) -> str:
        return "'else' without an enclosing conditional context"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'else' used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("'else' must follow an 'if' block",)

    def help(self) -> str | None:
        return "add a preceding 'if' block, or remove the 'else'"
