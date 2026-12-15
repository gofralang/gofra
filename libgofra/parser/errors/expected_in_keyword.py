from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ExpectedInKeywordError(DiagnosticSpec):
    code = "expected-in-keyword"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return f"expected 'in' keyword in 'for' block, got '{self.token_type_name}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'in' expected here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("'for' loops are written as `for <name> in <range>`",)

    def help(self) -> str | None:
        return "add the 'in' keyword after the iterator name"
