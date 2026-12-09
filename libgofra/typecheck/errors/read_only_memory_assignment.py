from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ReadOnlyMemoryAssignmentError(DiagnosticSpec):
    """Raised when a write operation is attempted on a pointer marked as STATIC_READONLY."""

    code = "read-only-memory-assignment"

    at: TokenLocation

    def message(self) -> str:
        return "illegal assignment to read-only memory"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "write to read-only memory here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            (
                "this memory is located in a STATIC_READONLY segment, "
                "which is hardware-protected against writes at runtime"
            ),
        )

    def help(self) -> str | None:
        return "write to a mutable memory location instead, or copy the data first"
