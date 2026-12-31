from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation
from libgofra.types import Type


@dataclass(frozen=True, slots=True)
class IndexWithZeroStrideError(DiagnosticSpec):
    code = "index-with-zero-stride"

    t: Type
    underlying_type: Type
    at: TokenLocation

    def message(self) -> str:
        return f"cannot index type '{self.t}': element size is zero"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "indexing here", primary=True),)

    def notes(self) -> Sequence[str]:
        notes = []
        if str(self.t) != str(self.underlying_type):
            notes.append(
                f"'{self.t}' resolves to underlying type '{self.underlying_type}'",
            )
        notes.append(
            f"underlying type '{self.underlying_type}' has size "
            f"{self.underlying_type.size_in_bytes} bytes, so every index maps to the same address",
        )
        return tuple(notes)

    def help(self) -> str | None:
        return "index a type with non-zero size, or avoid indexing this value"
