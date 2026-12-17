from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types._base import Type


@dataclass(frozen=True, slots=True)
class EntryPointParametersMismatchError(DiagnosticSpec):
    code = "entry-point-parameters-mismatch"

    parameters: Sequence[Type]
    entry_point_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"entry point function '{self.entry_point_name}' violates "
            f"its parameters type contract"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "entry point defined here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "the entry point function cannot accept any parameters",
            f"but it currently has parameters: {self.parameters}",
        )

    def help(self) -> str | None:
        return "remove the parameters from the entry point function"
