from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.linter.diagnostics import LintDiagnostic


@dataclass(frozen=True, slots=True)
class LinterRuleDenied(DiagnosticSpec):
    diagnostic: LintDiagnostic

    @property
    def code(self) -> str:  # type: ignore[override]
        return self.diagnostic.rule_id

    def message(self) -> str:
        return (
            f"lint rule '{self.diagnostic.rule_id}' denied: {self.diagnostic.message}"
        )

    def labels(self) -> Sequence[Label]:
        if self.diagnostic.at is None:
            return ()
        return (
            Label(self.diagnostic.at, "denied by lint configuration", primary=True),
        )

    def help(self) -> str | None:
        return f"fix the code or lower the level of rule '{self.diagnostic.rule_id}' in the linter config"
