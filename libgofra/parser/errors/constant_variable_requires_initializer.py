from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ConstantVariableRequiresInitializerError(DiagnosticSpec):
    code = "constant-variable-requires-initializer"

    varname: str
    at: TokenLocation

    def message(self) -> str:
        return f"constant variable '{self.varname}' requires an initializer"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "defined here without an initial value", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("a constant without an initial value has almost no semantic sense",)

    def help(self) -> str | None:
        return "add an initializer, or use a non-constant variable"
