from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types._base import Type


@dataclass(frozen=True, slots=True)
class CannotCastToGivenTypeError(DiagnosticSpec):
    """Raised when a typecast between two types is not allowed."""

    code = "cannot-cast-to-given-type"

    source: Type
    target: Type
    at: TokenLocation

    def message(self) -> str:
        return f"cannot cast '{self.source}' to '{self.target}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "typecast here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            f"from: {self.source} ({self.source.size_in_bytes} bytes)",
            f"to:   {self.target} ({self.target.size_in_bytes} bytes)",
            (
                "failed to find any safe possible cast strategy "
                "(REINTERPRET, TRUNCATE, EXTEND, NORMALIZE_BOOL)"
            ),
            "prohibited to use the REINTERPRET cast",
        )

    def help(self) -> str | None:
        return "cast through an intermediate type, or use a supported cast strategy"
