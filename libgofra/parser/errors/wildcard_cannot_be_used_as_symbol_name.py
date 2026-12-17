from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class WildcardCannotBeUsedAsSymbolNameError(DiagnosticSpec):
    code = "wildcard-cannot-be-used-as-symbol-name"

    at: TokenLocation

    def message(self) -> str:
        return "wildcard '_' cannot be used as an identifier here"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'_' used as symbol name", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            (
                "'_' is only allowed as a parameter name (for now), "
                "to mark it as never used or usable"
            ),
        )

    def help(self) -> str | None:
        return "use a real identifier, or use '_' only as a parameter name"
