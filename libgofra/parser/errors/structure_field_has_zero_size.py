from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types._base import Type
from libgofra.types.composite.structure import StructureType


@dataclass(frozen=True, slots=True)
class StructureFieldHasZeroError(DiagnosticSpec):
    code = "structure-field-has-zero-size"

    structure: StructureType
    at: TokenLocation
    field_type: Type
    field_name: str

    def message(self) -> str:
        return (
            f"field '{self.field_name}' of structure '{self.structure.name}' "
            f"has zero size"
        )

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.at,
                f"field type '{self.field_type}' has zero size",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        return (
            f"type '{self.field_type}' occupies {self.field_type.size_in_bytes} bytes",
        )

    def help(self) -> str | None:
        return "use a field type with non-zero size, or remove the field"
