from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ExpressionResultExceedsStackCellError(DiagnosticSpec):
    code = "expression-result-exceeds-stack-cell"

    type_name: str
    size_in_bytes: int
    at: TokenLocation

    def message(self) -> str:
        return (
            f"cannot load expression result onto stack: type '{self.type_name}' "
            f"is {self.size_in_bytes} bytes (stack-cell overflow)"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "expression result used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("a single expression result must fit into a stack cell (8 bytes)",)

    def help(self) -> str | None:
        return (
            "load the value through a pointer/reference instead; aggregates larger than "
            "16 bytes can be passed to functions by value on AArch64 targets, composites "
            "of 9..16 bytes are not supported yet"
        )
