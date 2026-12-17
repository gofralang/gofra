from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.hir.function import Function
from libgofra.lexer.tokens import TokenLocation
from libgofra.types import Type
from libgofra.types.composite.function import FunctionType


@dataclass(frozen=True, slots=True)
class MissingFunctionArgumentsTypecheckError(DiagnosticSpec):
    code = "missing-function-arguments"

    typestack: Sequence[Type]
    caller: Function
    callee: Function | FunctionType
    at: TokenLocation

    @property
    def _callee_name(self) -> str:
        return self.callee.name if isinstance(self.callee, Function) else "(anonymous)"

    @property
    def _callee_defined_at(self) -> TokenLocation | str:
        return (
            self.callee.defined_at
            if isinstance(self.callee, Function)
            else "(anonymous)"
        )

    def message(self) -> str:
        missing_count = len(self.callee.parameters) - len(self.typestack)
        return f"not enough function arguments: {missing_count} missing"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "not enough arguments here", primary=True),)

    def notes(self) -> Sequence[str]:
        missing_count = len(self.callee.parameters) - len(self.typestack)
        return (
            (
                f"function '{self._callee_name}' defined at {self._callee_defined_at} "
                f"expects {missing_count} more argument(s) on the stack"
            ),
            f"mismatch (stack): {self.typestack} != {self.callee.parameters}",
            f"called from '{self.caller.name}' at {self.at}",
        )

    def help(self) -> str | None:
        return "push the missing arguments onto the stack before the call"
