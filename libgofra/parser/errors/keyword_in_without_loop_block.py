from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.keywords import Keyword
from libgofra.lexer.tokens import Token


@dataclass(frozen=True, slots=True)
class KeywordInWithoutLoopBlockError(DiagnosticSpec):
    code = "keyword-in-without-loop-block"

    token: Token

    def message(self) -> str:
        return f"keyword '{Keyword.IN.name.lower()}' used outside of a loop"

    def labels(self) -> Sequence[Label]:
        return (Label(self.token.location, "no enclosing loop header", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            (
                f"'{Keyword.IN.name.lower()}' may only appear as part of "
                f"a '{Keyword.FOR.name.lower()}' loop header"
            ),
        )

    def help(self) -> str | None:
        return f"start the loop with '{Keyword.FOR.name.lower()}' or remove the keyword"
