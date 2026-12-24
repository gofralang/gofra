from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import Token


@dataclass(frozen=True, slots=True)
class ConditionalNoMacroName(DiagnosticSpec):
    code = "preprocessor-conditional-no-macro-name"

    conditional_token: Token

    def message(self) -> str:
        return "no macro name after preprocessor condition"

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.conditional_token.location,
                "expected a macro name after this",
                primary=True,
            ),
        )

    def help(self) -> str | None:
        return "add a macro name, e.g. `#ifdef NAME`"


@dataclass(frozen=True, slots=True)
class StrayConditionalBranch(DiagnosticSpec):
    code = "preprocessor-stray-conditional-branch"

    branch_token: Token

    def message(self) -> str:
        return f"`{self.branch_token.text}` outside of any conditional block"

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.branch_token.location,
                "this branch has no matching `#ifdef` or `#ifndef`",
                primary=True,
            ),
        )

    def help(self) -> str | None:
        return "open the branch with `#ifdef NAME` or `#ifndef NAME` first"


@dataclass(frozen=True, slots=True)
class UnclosedConditionalBlock(DiagnosticSpec):
    code = "preprocessor-unclosed-conditional-block"

    conditional_token: Token

    def message(self) -> str:
        return "unclosed preprocessor conditional block"

    def labels(self) -> Sequence[Label]:
        return (
            Label(self.conditional_token.location, "block opened here", primary=True),
        )

    def notes(self) -> Sequence[str]:
        return (
            "the file ended (or switched to another file) before the block was closed",
        )

    def help(self) -> str | None:
        return "add the missing `#endif`"
