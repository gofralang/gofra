from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ParserDirtyNonPreprocessedTokenError(DiagnosticSpec):
    code = "parser-dirty-non-preprocessed-token"

    at: TokenLocation
    token_text: str

    def message(self) -> str:
        return "got dirty non-preprocessed token from the tokenizer"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"dirty token '{self.token_text}'", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "this is probably not a language user fault",
            "did you forget to run the preprocessor stage to resolve these tokens?",
        )

    def help(self) -> str | None:
        return "run the preprocessor before the parser"


@dataclass(frozen=True, slots=True)
class ParserExhaustiveContextStackError(DiagnosticSpec):
    code = "parser-exhaustive-context-stack"

    def message(self) -> str:
        return "exhaustive context stack"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (
            "all context blocks should be folded at the end",
            "do you have an unclosed block?",
        )

    def help(self) -> str | None:
        return "close all opened blocks"


@dataclass(frozen=True, slots=True)
class ParserUnfinishedWhileDoBlockError(DiagnosticSpec):
    code = "parser-unfinished-while-do-block"

    at: TokenLocation

    def message(self) -> str:
        return "unclosed 'while ... do' block"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "block opened here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "expected an 'end' block after 'do' and a 'do' after 'while'",
            "did you forget to open or close the 'do' block?",
        )

    def help(self) -> str | None:
        return "add the missing 'do' and/or 'end' keyword"


@dataclass(frozen=True, slots=True)
class ParserUnfinishedIfBlockError(DiagnosticSpec):
    code = "parser-unfinished-if-block"

    at: TokenLocation

    def message(self) -> str:
        return "unclosed 'if' block"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "block opened here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "expected an 'end' block after 'if'",
            "did you forget to close the 'if' block?",
        )

    def help(self) -> str | None:
        return "add the missing 'end' keyword"


@dataclass(frozen=True, slots=True)
class ParserUnknownIdentifierError(DiagnosticSpec):
    code = "parser-unknown-identifier-error"

    at: TokenLocation
    identifier: str
    best_match: str | None = None

    def message(self) -> str:
        return f"encountered an unknown identifier '{self.identifier}'"

    def labels(self) -> Sequence[Label]:
        return (
            Label(self.at, f"unknown identifier '{self.identifier}'", primary=True),
        )

    def notes(self) -> Sequence[str]:
        return ("identifiers must be defined before they are used",)

    def help(self) -> str | None:
        if self.best_match:
            return f"did you mean '{self.best_match}'?"
        return None


@dataclass(frozen=True, slots=True)
class ParserNoWhileOrForBeforeDoError(DiagnosticSpec):
    code = "parser-no-while-or-for-before-do"

    at: TokenLocation

    def message(self) -> str:
        return "no 'while'/'for' before 'do'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'do' used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "expected a 'while'/'for' block before 'do'",
            "did you forget to add the starting block?",
        )

    def help(self) -> str | None:
        return "start the loop with 'while' or 'for'"


@dataclass(frozen=True, slots=True)
class ParserEndAfterWhileError(DiagnosticSpec):
    code = "parser-end-after-while"

    at: TokenLocation

    def message(self) -> str:
        return "'end' after 'while' block"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'end' used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "expected a 'do' block after 'while'",
            "did you forget to add the 'do' block?",
        )

    def help(self) -> str | None:
        return "add the missing 'do' block"


@dataclass(frozen=True, slots=True)
class ParserEndWithoutContextError(DiagnosticSpec):
    code = "parser-end-without-context"

    at: TokenLocation

    def message(self) -> str:
        return "'end' used without context"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'end' used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "expected a context block before 'end'",
            "did you forget to add a context block?",
        )

    def help(self) -> str | None:
        return "add a preceding block, or remove the 'end'"


@dataclass(frozen=True, slots=True)
class ParserNoWhileConditionOperatorsError(DiagnosticSpec):
    code = "parser-no-while-condition-operators"

    at: TokenLocation

    def message(self) -> str:
        return "'while ... do' used without a condition"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'while' used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "expected at least something in the condition before 'do'",
            "this will lead to an infinite loop, which may cause undefined behavior",
            "please use 'while true do .. end' if this is your intent",
        )

    def help(self) -> str | None:
        return "add a condition before 'do'"


@dataclass(frozen=True, slots=True)
class ParserEmptyIfBodyError(DiagnosticSpec):
    code = "parser-empty-if-body"

    at: TokenLocation

    def message(self) -> str:
        return "'if' condition has no body"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'if' used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "an 'if' condition should always have a body, otherwise it has no effect",
        )

    def help(self) -> str | None:
        return "add a body to the 'if' block"


@dataclass(frozen=True, slots=True)
class ParserVariableNameAlreadyDefinedAsVariableError(DiagnosticSpec):
    code = "parser-variable-name-already-defined-as-variable"

    at: TokenLocation
    name: str

    def message(self) -> str:
        return f"variable '{self.name}' is already defined"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "redefinition here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("variable names must be unique within their scope",)

    def help(self) -> str | None:
        return "rename the variable, or remove the previous definition"


@dataclass(frozen=True, slots=True)
class ParserTopLevelError(DiagnosticSpec):
    code = "parser-top-level"

    at: TokenLocation

    def message(self) -> str:
        return "entry point function cannot be external or inlined"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "entry point defined here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the entry point must be a normal (non-extern, non-inline) function",)

    def help(self) -> str | None:
        return "remove the 'extern' or 'inline' modifier from the entry point"


@dataclass(frozen=True, slots=True)
class ParserAddressOfTargetError(DiagnosticSpec):
    code = "parser-address-of-target"

    at: TokenLocation
    got: str

    def message(self) -> str:
        return f"expected an identifier after '&' (address-of), got '{self.got}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "address-of used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            (
                "address-of is written as `&variable` "
                "(with no space between the symbol and the variable)"
            ),
        )

    def help(self) -> str | None:
        return "use `&<identifier>` as the address-of target"


@dataclass(frozen=True, slots=True)
class ParserUnknownAddressOfTargetError(DiagnosticSpec):
    code = "parser-unknown-address-of-target"

    at: TokenLocation
    identifier: str

    def message(self) -> str:
        return f"unknown variable '{self.identifier}' used as address-of target"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"unknown variable '{self.identifier}'", primary=True),)

    def notes(self) -> Sequence[str]:
        return (f"it is used as `&{self.identifier}`, but no such variable is known",)

    def help(self) -> str | None:
        return "declare the variable before taking its address, or check the spelling"
