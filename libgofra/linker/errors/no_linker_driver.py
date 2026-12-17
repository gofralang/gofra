from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from libgofra.diagnostics import DiagnosticSpec
from libgofra.targets.target import Target

if TYPE_CHECKING:
    from libgofra.linker.drivers import LinkerDriver


@dataclass(frozen=True, slots=True)
class NoLinkerDriver(DiagnosticSpec):
    code = "linker-no-driver"

    target: Target
    supported_drivers: "Iterable[LinkerDriver]"

    def message(self) -> str:
        return f"no linker driver found for target '{self.target.triplet}'"

    def notes(self) -> Sequence[str]:
        names = ", ".join(d.name for d in self.supported_drivers) or "none"
        return (
            f"supported drivers (may be missing on this system): {names}",
            "if you override driver config, ensure it is supported and exists",
        )

    def help(self) -> str | None:
        return "install a suitable linker for this target"
