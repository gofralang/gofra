from collections.abc import Sequence
from dataclasses import dataclass
from difflib import get_close_matches

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types.composite import UnionType
from libgofra.types.composite.structure import StructureType


@dataclass(frozen=True, slots=True)
class UnknownFieldAccessorError(DiagnosticSpec):
    code = "unknown-field-accessor"

    field: str
    at: TokenLocation
    aggregate: StructureType | UnionType

    @property
    def _kind(self) -> str:
        return "structure" if isinstance(self.aggregate, StructureType) else "union"

    @property
    def _known_fields(self) -> list[str]:
        if isinstance(self.aggregate, StructureType):
            return list(self.aggregate.natural_fields)
        return list(self.aggregate.members)

    def message(self) -> str:
        return f"{self._kind} '{self.aggregate.name}' has no field '{self.field}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "unknown field", primary=True),)

    def notes(self) -> Sequence[str]:
        known = ", ".join(self._known_fields) or "none"
        return (f"type: {self.aggregate}", f"known fields: {known}")

    def help(self) -> str | None:
        match = get_close_matches(self.field, self._known_fields, n=1)
        return f"did you mean '{match[0]}'?" if match else None
