from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import Token

type Scope = Literal["global", "local"]


@dataclass(frozen=True, slots=True)
class KeywordInWrongScopeError(DiagnosticSpec):
    """A keyword is used in a scope where it is not allowed.

    `expected` is the scope the keyword belongs to: "local" for keywords that
    are only valid inside a function body, "global" for root-only keywords.
    """

    code = "keyword-in-wrong-scope"

    token: Token
    expected: Scope

    def _keyword(self) -> str:
        name = getattr(self.token.value, "name", None)
        return (name or self.token.text).lower()

    @property
    def _used_in(self) -> str:
        return "global scope" if self.expected == "local" else "a local scope"

    def message(self) -> str:
        return f"keyword '{self._keyword()}' cannot be used in {self._used_in}"

    def labels(self) -> Sequence[Label]:
        kind = "local-only" if self.expected == "local" else "root-only"
        return (Label(self.token.location, f"{kind} keyword", primary=True),)

    def notes(self) -> Sequence[str]:
        if self.expected == "local":
            return ("this keyword is only valid inside a function body",)
        return ("this keyword is only valid at the top level, outside any function",)

    def help(self) -> str | None:
        if self.expected == "local":
            return "move it inside a function, or remove it"
        return "move it to the top level, or remove it"
