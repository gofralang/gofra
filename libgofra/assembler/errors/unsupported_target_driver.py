from dataclasses import dataclass
from typing import TYPE_CHECKING

from libgofra.diagnostics import DiagnosticSpec
from libgofra.targets.target import Target

if TYPE_CHECKING:
    from libgofra.assembler.drivers import AssemblerDriver


@dataclass(frozen=True, slots=True)
class UnsupportedTargetDriver(DiagnosticSpec):
    code = "driver-does-not-support-target"

    target: Target
    driver: "AssemblerDriver"

    def message(self) -> str:
        return (
            f"{self.driver.name} driver does not support target '{self.target.triplet}'"
        )

    def help(self) -> str | None:
        return "use another assembler driver for this target"
