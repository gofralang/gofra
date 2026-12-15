from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ForRangeBoundHasInvalidTypeError(DiagnosticSpec):
    code = "for-range-bound-has-invalid-type"

    name: str
    at: TokenLocation
    holder_type_name: str

    def message(self) -> str:
        return (
            f"range bound '{self.name}' has type '{self.holder_type_name}', "
            f"expected i64 or an array"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "range bound used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("range bounds must be i64 or array types",)

    def help(self) -> str | None:
        return "use an i64 value or an array as the range bound"
