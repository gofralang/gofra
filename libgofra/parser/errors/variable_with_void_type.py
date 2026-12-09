from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types.primitive.void import VoidType


@dataclass(frozen=True, slots=True)
class VariableCannotHasVoidTypeParserError(DiagnosticSpec):
    code = "parser-variable-has-void-type"

    varname: str
    defined_at: TokenLocation

    def message(self) -> str:
        return f"variable '{self.varname}' cannot have type '{VoidType()}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.defined_at, "variable defined here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "void type is prohibited for variable types",
            (
                f"type '{VoidType()}' has zero size, so the variable "
                "cannot hold any value or invariant"
            ),
        )

    def help(self) -> str | None:
        return "declare the variable with a type that has non-zero size"
