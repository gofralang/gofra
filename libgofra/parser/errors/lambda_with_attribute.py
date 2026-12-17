from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation

type LambdaAttribute = Literal["extern", "inline", "visibility"]

_REASONS: dict[str, str] = {
    "extern": "a lambda has its body defined in place, so it cannot be an external symbol",
    "inline": "a lambda is an anonymous in-place function, so it cannot be marked inline",
    "visibility": "a lambda has no name, so visibility modifiers have nothing to apply to",
}


@dataclass(frozen=True, slots=True)
class LambdaWithAttributeError(DiagnosticSpec):
    code = "lambda-with-attribute"

    at: TokenLocation
    attr: LambdaAttribute

    def message(self) -> str:
        return f"lambdas cannot have the '{self.attr}' attribute"

    def labels(self) -> Sequence[Label]:
        return (
            Label(self.at, f"'{self.attr}' is not allowed on a lambda", primary=True),
        )

    def notes(self) -> Sequence[str]:
        return (_REASONS[self.attr],)

    def help(self) -> str | None:
        if self.attr == "extern":
            return "remove the attribute, or declare a named extern function instead"
        if self.attr == "inline":
            return "remove the attribute, or declare a named inline function instead"
        return "remove the attribute, or declare a named function with the desired visibility"
