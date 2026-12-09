from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class UserDefinedCompileTimeError(DiagnosticSpec):
    code = "user-defined-compile-time-error"

    at: TokenLocation
    message_text: str

    def message(self) -> str:
        return f"compile-time error: '{self.message_text}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "raised here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("this was raised from `compile_error` inside source code",)

    def help(self) -> str | None:
        return None
