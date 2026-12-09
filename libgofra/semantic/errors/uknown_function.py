from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class UnknownFunctionError(DiagnosticSpec):
    code = "unknown-function"

    at: TokenLocation
    name: str

    def message(self) -> str:
        return f"unknown function '{self.name}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "not found", primary=True),)
