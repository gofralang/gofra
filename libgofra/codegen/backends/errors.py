from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec


@dataclass(frozen=True, slots=True)
class FrameTableNotLocatable(DiagnosticSpec):
    code = "frame-table-not-locatable"

    local_space_size: int
    store_pair_max_range: int

    def message(self) -> str:
        return (
            f"local variables do not fit in the stack frame "
            f"({self.local_space_size} bytes, max {self.store_pair_max_range})"
        )

    def notes(self) -> Sequence[str]:
        return (
            f"aligned local frame size: {self.local_space_size} bytes",
            f"maximum supported frame size: {self.store_pair_max_range} bytes",
            "this is a current limitation of the compiler backend",
        )

    def help(self) -> str | None:
        return "move big local variables into global space"
