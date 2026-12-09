from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class TypeDefinitionAlreadyExistsError(DiagnosticSpec):
    code = "type-definition-already-exists"

    typename: str
    redefined_at: TokenLocation
    first_at: TokenLocation | None = None

    def message(self) -> str:
        return f"type '{self.typename}' is already defined"

    def labels(self) -> Sequence[Label]:
        labels = [Label(self.redefined_at, "redefined here", primary=True)]
        if self.first_at is not None:
            labels.append(Label(self.first_at, "first defined here"))
        return tuple(labels)

    def help(self) -> str | None:
        return "rename one of the types, or remove the duplicate definition"
