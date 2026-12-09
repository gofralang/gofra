from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types._base import Type


@dataclass(frozen=True, slots=True)
class FieldAccessOnNonAggregateTypeError(DiagnosticSpec):
    code = "field-access-on-non-aggregate"

    bound_type: Type
    at: TokenLocation
    field: str | None = None

    def message(self) -> str:
        if self.field is not None:
            return f"cannot access field '{self.field}' on non-aggregate type '{self.bound_type}'"
        return f"cannot access field on non-aggregate type '{self.bound_type}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"type is '{self.bound_type}'", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("pointers are auto-dereferenced by one level only",)

    def help(self) -> str | None:
        return "dereference nested pointers explicitly before accessing the field"
