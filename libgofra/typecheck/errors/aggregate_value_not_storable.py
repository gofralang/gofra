from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class AggregateValueNotStorableError(DiagnosticSpec):
    code = "aggregate-value-not-storable"

    at: TokenLocation

    def message(self) -> str:
        return "cannot store an aggregate value onto stack cell-sized storage"

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.at,
                "aggregate value stored here",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        return (
            "an aggregate larger than a stack cell travels as an address (invisible reference),",
            "not as a raw value, so it cannot be assigned through a scalar-sized store",
        )

    def help(self) -> str | None:
        return "store fields one by one, or keep and pass the aggregate by pointer (`*T`)"
