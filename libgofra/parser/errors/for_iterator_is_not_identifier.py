from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ForIteratorIsNotIdentifierError(DiagnosticSpec):
    code = "for-iterator-is-not-identifier"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"'for' loop expected an identifier as the iterator, "
            f"got '{self.token_type_name}'"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "not an identifier", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the 'for' loop iterator must be an identifier",)

    def help(self) -> str | None:
        return "use an identifier as the 'for' loop iterator"
