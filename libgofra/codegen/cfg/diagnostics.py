from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from libgofra.diagnostics import DiagnosticSpec, Label

if TYPE_CHECKING:
    from collections.abc import Sequence


@dataclass(frozen=True, slots=True)
class GofraCFGValidationError(DiagnosticSpec):
    code = "codegen-cfg-validation-error"

    function_name: str
    block_id: int | None
    reason: str

    def message(self) -> str:
        where = f"block {self.block_id}" if self.block_id is not None else "cfg"
        return (
            f"CFG validation failed in '{self.function_name}' ({where}): {self.reason}"
        )

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ()

    def help(self) -> str | None:
        return None
