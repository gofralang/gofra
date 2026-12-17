from dataclasses import dataclass

from libgofra.codegen.abi.aarch64 import AARCH64ABI, DarwinAARCH64ABI
from libgofra.codegen.abi.amd64 import (
    AMD64ABI,
    SystemVAMD64ABI,
    WindowsAMD64ABI,
)
from libgofra.diagnostics import DiagnosticSpec, FatalError
from libgofra.targets import Target


@dataclass(frozen=True, slots=True)
class NoAbiForTarget(DiagnosticSpec):
    code = "no-known-target-abi"
    target: Target

    def message(self) -> str:
        return f"no ABI is known for target '{self.target.triplet}'"


def get_aarch64_abi(target: Target) -> AARCH64ABI:
    match target.operating_system:
        case "Darwin":
            return DarwinAARCH64ABI()
        case _:
            raise FatalError(NoAbiForTarget(target))


def get_amd64_abi(target: Target) -> AMD64ABI:
    match target.operating_system:
        case "Linux" | "Darwin":
            return SystemVAMD64ABI()
        case "Windows":
            return WindowsAMD64ABI()
        case _:
            raise FatalError(NoAbiForTarget(target))
