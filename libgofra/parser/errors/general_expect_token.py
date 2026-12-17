from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import Token, TokenType


@dataclass(frozen=True, slots=True)
class ExpectedTokenByParserError(DiagnosticSpec):
    code = "expected-token"

    expected: TokenType
    got: Token

    def message(self) -> str:
        return f"expected {self._name(self.expected)}, got {self._name(self.got.type)}"

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.got.location,
                f"expected {self._name(self.expected)} here",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        # Текст токена полезен, если он отличается от имени типа (например, ключевое слово)
        text = getattr(self.got, "text", None)
        if text:
            return (f"found '{text}'",)
        return ()

    @staticmethod
    def _name(token_type: TokenType) -> str:
        return token_type.name.lower().replace("_", " ")
