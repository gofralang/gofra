from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types.composite.structure import StructureType


@dataclass(frozen=True, slots=True)
class StructureHasZeroSizeError(DiagnosticSpec):
    code = "structure-has-zero-size"

    structure: StructureType
    at: TokenLocation

    def message(self) -> str:
        return f"structure '{self.structure.name}' has zero size"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "structure defined here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            (
                "a structure that contains itself by value has infinite size, "
                "which is reported as zero"
            ),
        )

    def help(self) -> str | None:
        return "store a pointer to the structure instead of the structure itself"
