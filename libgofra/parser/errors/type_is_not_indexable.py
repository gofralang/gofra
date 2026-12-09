from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types import ArrayType, PointerType, Type


@dataclass(frozen=True, slots=True)
class NotIndexableError(DiagnosticSpec):
    code = "type-is-not-indexable"

    type_: Type
    at: TokenLocation

    def message(self) -> str:
        return f"cannot apply index `[..]` to type '{self.type_}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"type is '{self.type_}'", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("only arrays and pointers can be indexed",)

    def help(self) -> str | None:
        return (
            f"use a pointer ('{PointerType(self.type_)}') "
            f"or an array ('{ArrayType(self.type_, 0)}') instead"
        )
