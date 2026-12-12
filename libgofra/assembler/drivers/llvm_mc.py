"""LLVM MC assembler driver.

`llvm-mc` is the command-line frontend to LLVM's MC layer.

Requires `llvm-mc` on PATH
"""

from __future__ import annotations

from typing import TYPE_CHECKING, override

from libgofra.assembler.drivers._base import AssemblerDriver
from libgofra.assembler.drivers._llvm_family import to_llvm_family_target_triple
from libgofra.assembler.errors import UnsupportedTargetDriver
from libgofra.diagnostics import FatalError

if TYPE_CHECKING:
    from pathlib import Path

    from libgofra.config.model import Config
    from libgofra.targets.target import Target


class LLVMMcAssemblerDriver(AssemblerDriver):
    """Assembler driver backed by `llvm-mc` (LLVM MC layer)."""

    @property
    @override
    def name(self) -> str:
        return "llvm-mc"

    @property
    @override
    def default_executable(self) -> str:
        return "llvm-mc"

    @override
    def is_supported(self, target: Target) -> bool:
        return target.architecture in ("ARM64", "AMD64")

    @override
    def _build_command(
        self,
        in_assembly_file: Path,
        out_object_file: Path,
        config: Config,
    ) -> list[str | Path]:
        """Compose the `llvm-mc` command to assemble an object file."""
        executable = self._resolve_executable(config)
        assert executable

        llvm_triplet = to_llvm_family_target_triple(config.target)
        if not llvm_triplet:
            raise FatalError(UnsupportedTargetDriver(config.target, driver=self))

        # fmt: off
        command: list[str | Path] = [
            executable,
            f"-triple={llvm_triplet}",
            "-filetype=obj",
            in_assembly_file,
            *config.assembler.additional_flags,
            "-o", out_object_file,
        ]
        # fmt: on

        if config.assembler.debug_symbols:
            command.append("-g")
            command.append("-gdwarf-4")

        return command
