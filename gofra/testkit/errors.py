from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import Token, TokenLocation


@dataclass(frozen=True, slots=True)
class TestkitExpectedExitCodeMustBeIntError(DiagnosticSpec):
    code = "testkit-expected-exit-code-must-be-int"

    at: TokenLocation
    token: Token

    def message(self) -> str:
        return "expected TESTKIT_EXPECTED_EXIT_CODE to be an integer"

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.at,
                f"got '{self.token.type.name}' instead of an integer",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        return ("TESTKIT_EXPECTED_EXIT_CODE must be an integer value",)

    def help(self) -> str | None:
        return "provide an integer value for TESTKIT_EXPECTED_EXIT_CODE"


@dataclass(frozen=True, slots=True)
class TestkitInternalAssemblerError(DiagnosticSpec):
    code = "testkit-internal-assembler"

    def message(self) -> str:
        return "failed to perform the assembler driver stage"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ("see stdout for more information",)

    def help(self) -> str | None:
        return None


@dataclass(frozen=True, slots=True)
class TestkitInternalLinkerError(DiagnosticSpec):
    code = "testkit-internal-linker"

    def message(self) -> str:
        return "failed to perform the linker driver stage"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ("see stdout for more information",)

    def help(self) -> str | None:
        return None
