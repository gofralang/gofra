from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.assembler.drivers._driver_protocol import AssemblerDriverProtocol
from libgofra.diagnostics import DiagnosticSpec
from libgofra.targets.target import Target


@dataclass(frozen=True, slots=True)
class NoAssemblerDriver(DiagnosticSpec):
    code = "no-assembler-driver"

    target: Target
    supported_drivers: Sequence[type[AssemblerDriverProtocol]]

    def message(self) -> str:
        return f"no assembler driver for target '{self.target.triplet}'"

    def notes(self) -> Sequence[str]:
        names = ", ".join(d().name for d in self.supported_drivers) or "none"
        return (f"supported drivers (may be missing on this system): {names}",)

    def help(self) -> str | None:
        return "install a suitable assembler for this target"


@dataclass(frozen=True, slots=True)
class ClangDoesNotSupportWasm(DiagnosticSpec):
    code = "clang-does-not-support-wasm"

    target: Target

    def message(self) -> str:
        return (
            f"clang driver does not support WebAssembly target '{self.target.triplet}'"
        )

    def help(self) -> str | None:
        return "use another assembler driver for this target (e.g. wabt)"
