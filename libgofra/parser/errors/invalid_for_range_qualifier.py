from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class InvalidForRangeQualifierError(DiagnosticSpec):
    code = "invalid-for-range-qualifier"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"'for' loop expects an integer or an identifier as the range "
            f"qualifier, got '{self.token_type_name}'"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "invalid range qualifier", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the range qualifier must be an integer or an identifier",)

    def help(self) -> str | None:
        return "use an integer or an identifier as the range qualifier"
