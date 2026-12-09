from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path
    from subprocess import CalledProcessError, TimeoutExpired

    from libgofra.targets import Target


class TestStatus(Enum):
    SKIPPED = auto()

    TOOLCHAIN_ERROR = auto()
    EXPECTED_TOOLCHAIN_ERROR = auto()

    IO_MISMATCH_ERROR = auto()

    ASSEMBLER_ERROR = auto()
    LINKER_ERROR = auto()

    EXECUTION_STATUS_ERROR = auto()
    EXECUTION_TIMEOUT_ERROR = auto()

    SUCCESS = auto()


@dataclass(frozen=True, slots=True)
class GofraTestkitIOMismatchError(DiagnosticSpec):
    code = "testkit-io-mismatch"

    expected_stdout: str
    actual_stdout: str

    def message(self) -> str:
        return "IO mismatch between expected and actual stdout"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (
            f"expected stdout: '{self.expected_stdout}'",
            f"actual stdout:   '{self.actual_stdout}'",
        )

    def help(self) -> str | None:
        return "update the expected stdout in the test, or fix the program output"


type ERROR = FatalError | CalledProcessError | TimeoutExpired


@dataclass(frozen=False)
class Test:
    target: Target

    path: Path
    status: TestStatus

    expected_exit_code: int = 0
    expected_error: str | None = None

    error: ERROR | None = None

    artifact_path: Path | None = None
