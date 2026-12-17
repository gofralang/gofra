from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class IndexOutOfBoundError(DiagnosticSpec):
    code = "index-out-of-bounds"

    index: int
    bound: int
    at: TokenLocation

    def message(self) -> str:
        return f"index {self.index} is out of bounds for size {self.bound}"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"index {self.index} is out of bounds", primary=True),)

    def notes(self) -> Sequence[str]:
        if self.bound > 0:
            return (f"size: {self.bound}, valid indices: 0..{self.bound - 1}",)
        return (f"size: {self.bound}, there are no valid indices",)

    def help(self) -> str | None:
        if self.index < 0:
            return "negative indices are not valid here, use an index from 0"
        if self.bound > 0:
            return f"use an index between 0 and {self.bound - 1}"
        return None
