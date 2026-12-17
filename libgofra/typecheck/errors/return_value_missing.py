from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.hir.function import Function


@dataclass(frozen=True, slots=True)
class ReturnValueMissingTypecheckError(DiagnosticSpec):
    code = "return-value-missing"

    owner: Function

    def message(self) -> str:
        return f"return value of type '{self.owner.return_type}' is missing"

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.owner.defined_at,
                "function defined here",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        return (
            (
                f"function '{self.owner.name}' returns '{self.owner.return_type}', "
                f"but the stack is empty at the end"
            ),
            "did you forget to push the return value?",
        )

    def help(self) -> str | None:
        return "push a value of the return type onto the stack before returning"
