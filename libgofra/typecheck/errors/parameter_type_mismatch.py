from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.hir.function import Function
from libgofra.lexer.tokens import TokenLocation
from libgofra.types import Type
from libgofra.types.composite.function import FunctionType


@dataclass(frozen=True, slots=True)
class ParameterTypeMismatchTypecheckError(DiagnosticSpec):
    code = "parameter-type-mismatch"

    expected_type: Type
    actual_type: Type
    callee: Function | FunctionType
    caller: Function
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
        return (
            f"parameter type mismatch: expected '{self.expected_type}', "
            f"got '{self.actual_type}'"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"argument of type '{self.actual_type}'", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            (
                f"function '{self._callee_name}' defined at {self._callee_defined_at} "
                f"expects parameter type '{self.expected_type}'"
            ),
            f"called from '{self.caller.name}' at {self.at}",
            f"mismatch: '{self.expected_type}' != '{self.actual_type}'",
        )

    def help(self) -> str | None:
        return "pass an argument of the expected type, or add an explicit typecast"
