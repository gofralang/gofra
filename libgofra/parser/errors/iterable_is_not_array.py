from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class IterableIsNotArrayError(DiagnosticSpec):
    code = "iterable-is-not-array"

    name: str
    at: TokenLocation
    holder_type_name: str

    def message(self) -> str:
        return f"'{self.name}' has type '{self.holder_type_name}', expected an array"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "iterable used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the iterable in a 'for-each' loop must be an array",)

    def help(self) -> str | None:
        return "use an array as the iterable"
