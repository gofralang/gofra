from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class CompositeByValueRequiresAArch64Error(DiagnosticSpec):
    code = "composite-by-value-requires-aarch64"

    at: TokenLocation

    def message(self) -> str:
        return "passing large aggregates by value requires the AArch64 backend"

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.at,
                "aggregate value passed by value here",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        return (
            "only the AArch64 backend implements the composite by-value calling convention so far",
        )

    def help(self) -> str | None:
        return "build for an `arm64-*` target, or pass the aggregate through an explicit pointer (`*T`)"
