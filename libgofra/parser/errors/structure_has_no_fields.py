from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types.composite.structure import StructureType


@dataclass(frozen=True, slots=True)
class StructureHasNoFieldsError(DiagnosticSpec):
    code = "structure-has-no-fields"

    structure: StructureType
    at: TokenLocation

    def message(self) -> str:
        return f"structure '{self.structure.name}' has no fields"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "structure defined here without fields", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "a structure without fields would have zero size, which is not allowed",
        )

    def help(self) -> str | None:
        return "add at least one field, or remove the structure"
