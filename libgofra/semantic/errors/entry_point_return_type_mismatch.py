from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types._base import Type


@dataclass(frozen=True, slots=True)
class EntryPointReturnTypeMismatchError(DiagnosticSpec):
    code = "entry-point-return-type-mismatch"

    return_type: Type
    entry_point_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"entry point function '{self.entry_point_name}' violates "
            f"its return type contract"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "entry point defined here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "the entry point function may only return `void` or `int`",
            f"but it currently has return type: {self.return_type}",
        )

    def help(self) -> str | None:
        return "change the entry point return type to `void` or `int`"
