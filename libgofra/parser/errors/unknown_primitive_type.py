from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class UnknownPrimitiveTypeError(DiagnosticSpec):
    code = "unknown-primitive-type"

    typename: str
    at: TokenLocation

    def message(self) -> str:
        return f"unknown type '{self.typename}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"unknown type '{self.typename}'", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "expected a known primitive type, an aliased type, or a structure name",
            "variable references are also accepted in some expressions",
        )

    def help(self) -> str | None:
        return "check the spelling, or declare the type before using it"
