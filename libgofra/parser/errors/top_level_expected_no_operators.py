from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.hir.operator import Operator


@dataclass(frozen=True, slots=True)
class TopLevelExpectedNoOperatorsError(DiagnosticSpec):
    code = "top-level-expected-no-operators"

    operator: Operator

    def message(self) -> str:
        return "operators are not allowed at top level"

    def labels(self) -> Sequence[Label]:
        return (
            Label(self.operator.location, "first top-level operator", primary=True),
        )

    def notes(self) -> Sequence[str]:
        return ("operators must appear inside local scopes, e.g. function bodies",)

    def help(self) -> str | None:
        return "move the operator into a function body"
