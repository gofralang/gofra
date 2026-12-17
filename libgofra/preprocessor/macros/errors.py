from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import Token, TokenLocation


@dataclass(frozen=True, slots=True)
class MacroRedefinesLanguageWord(DiagnosticSpec):
    code = "preprocessor-macro-redefines-language-word"

    location: TokenLocation
    name: str

    def message(self) -> str:
        return f"macro '{self.name}' redefines a language word"

    def labels(self) -> Sequence[Label]:
        return (
            Label(self.location, "this name is reserved by the language", primary=True),
        )

    def help(self) -> str | None:
        return "choose a different macro name"


@dataclass(frozen=True, slots=True)
class MacroRedefined(DiagnosticSpec):
    code = "preprocessor-macro-redefined"

    name: str
    redefined: TokenLocation
    original: TokenLocation

    def message(self) -> str:
        return f"macro '{self.name}' is already defined"

    def labels(self) -> Sequence[Label]:
        return (
            Label(self.redefined, "redefined here", primary=True),
            Label(self.original, "first defined here"),
        )

    def notes(self) -> Sequence[str]:
        return ("only a single definition is allowed for a macro",)

    def help(self) -> str | None:
        return "use `#undef` before redefining the macro"


@dataclass(frozen=True, slots=True)
class MacroNonIdentifierName(DiagnosticSpec):
    code = "preprocessor-macro-non-identifier-name"

    token: Token

    def message(self) -> str:
        return "macro name must be an identifier"

    def labels(self) -> Sequence[Label]:
        kind = self.token.type.name.lower()
        return (
            Label(
                self.token.location,
                f"expected an identifier, got {kind}",
                primary=True,
            ),
        )

    def help(self) -> str | None:
        return "use a plain identifier as the macro name"


@dataclass(frozen=True, slots=True)
class NoMacroName(DiagnosticSpec):
    code = "preprocessor-no-macro-name"

    location: TokenLocation

    def message(self) -> str:
        return "no macro name specified"

    def labels(self) -> Sequence[Label]:
        return (Label(self.location, "expected a macro name here", primary=True),)

    def help(self) -> str | None:
        return "check for an unfinished macro definition"
