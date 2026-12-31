from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ReferenceToConstantVariableError(DiagnosticSpec):
    code = "reference-to-constant-variable"

    name: str
    at: TokenLocation

    def message(self) -> str:
        return f"cannot take a reference of constant variable '{self.name}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "reference taken here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("constant variables have no mutable memory location",)

    def help(self) -> str | None:
        return "use the constant's value directly, or make the variable non-const"
