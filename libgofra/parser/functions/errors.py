from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ParserFunctionIsBothInlineAndExternalError(DiagnosticSpec):
    code = "parser-function-is-both-inline-and-external"

    at: TokenLocation

    def message(self) -> str:
        return "function cannot be both 'extern' and 'inline'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "conflicting modifiers here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "an external function has no body and is defined elsewhere",
            "behavior of an 'extern inline' function is unknown and prohibited",
        )

    def help(self) -> str | None:
        return "remove either the 'extern' or the 'inline' modifier"


@dataclass(frozen=True, slots=True)
class ParserFunctionModifierReappliedError(DiagnosticSpec):
    code = "parser-function-modifier-reapplied"

    at: TokenLocation

    def message(self) -> str:
        return "function modifier reapplied"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "modifier reapplied here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("there is no need to reapply the same function modifier",)

    def help(self) -> str | None:
        return "remove the duplicate modifier"


@dataclass(frozen=True, slots=True)
class ParserExpectedFunctionAfterFunctionModifiersError(DiagnosticSpec):
    code = "parser-expected-function-after-function-modifiers"

    at: TokenLocation

    def message(self) -> str:
        return "expected 'func' keyword after function modifiers"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "expected 'func' after this", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("function modifiers must be followed by the 'func' keyword",)

    def help(self) -> str | None:
        return "add the 'func' keyword after the modifiers"


@dataclass(frozen=True, slots=True)
class ParserExpectedFunctionReturnTypeError(DiagnosticSpec):
    code = "parser-expected-function-return-type"

    at: TokenLocation

    def message(self) -> str:
        return "expected function return type"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "return type expected here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("do you have an unfinished function definition?",)

    def help(self) -> str | None:
        return "add the return type after the parameter list"


@dataclass(frozen=True, slots=True)
class ParserFunctionNoNameError(DiagnosticSpec):
    code = "parser-function-no-name"

    at: TokenLocation

    def message(self) -> str:
        return "expected function name"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "function name expected here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("do you have an unfinished function definition?",)

    def help(self) -> str | None:
        return "add a function name after the 'func' keyword"


@dataclass(frozen=True, slots=True)
class ParserExpectedFunctionKeywordError(DiagnosticSpec):
    code = "parser-expected-function-keyword"

    at: TokenLocation

    def message(self) -> str:
        return "expected 'func' keyword"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "expected 'func' here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("do you have an unfinished function definition?",)

    def help(self) -> str | None:
        return "start the function definition with the 'func' keyword"
