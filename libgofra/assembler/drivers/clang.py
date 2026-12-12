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


class ClangAssemblerDriver(AssemblerDriver):
    """Driver for Clang LLVM assembler."""

    @property
    @override
    def name(self) -> str:
        return "clang"

    @property
    @override
    def default_executable(self) -> str:
        return "clang"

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
        """Construct Clang command to assemble given assembly file into object file.

        :param in_assembly_file: Path to assembly file as input
        :param out_object_file: Path to object file as output
        """
        executable = self._resolve_executable(config)
        assert executable

        llvm_triplet = to_llvm_family_target_triple(config.target)
        if not llvm_triplet:
            raise FatalError(UnsupportedTargetDriver(config.target, driver=self))

        # fmt: off
        command: list[str | Path] = [
            executable,
            "-target", llvm_triplet,
            "-c", in_assembly_file,
            "-x", "assembler", # Treat input as assembly
            *config.assembler.additional_flags,
        ]
        # fmt: on

        if config.assembler.debug_symbols:
            command.append("-g")
            command.append("-gdwarf-4")

        command.extend(("-o", out_object_file))
        return command
