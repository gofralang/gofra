from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec
from libgofra.targets.target import Target


@dataclass(frozen=True, slots=True)
class WasmCannotBeLinked(DiagnosticSpec):
    code = "wasm-cannot-be-linked"

    target: Target

    def message(self) -> str:
        return f"target '{self.target.triplet}' cannot be linked"

    def notes(self) -> Sequence[str]:
        return (
            "WebAssembly output is produced by the assembler stage, not by the linker",
        )

    def help(self) -> str | None:
        return "use the object output format for this target"
