from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class EntryPointFunctionAttributesError(DiagnosticSpec):
    code = "entry-point-function-attributes"

    entry_point_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"entry point function '{self.entry_point_name}' violates "
            f"its attributes signature"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "entry point defined here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the entry point function cannot be external or inlined",)

    def help(self) -> str | None:
        return "remove the 'extern' or 'inline' attribute from the entry point"
