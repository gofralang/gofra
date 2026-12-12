from __future__ import annotations

from typing import TYPE_CHECKING, override

from libgofra.assembler.drivers._base import AssemblerDriver

if TYPE_CHECKING:
    from pathlib import Path

    from libgofra.config.model import Config
    from libgofra.targets.target import Target


class WabtAssemblerDriver(AssemblerDriver):
    """Driver for WABT wat2wasm assembler (transpiler)."""

    @property
    @override
    def name(self) -> str:
        return "wabt{wat2wasm}"

    @property
    @override
    def default_executable(self) -> str:
        return "wat2wasm"

    @override
    def is_supported(self, target: Target) -> bool:
        return target.architecture == "WASM32"

    @override
    def _build_command(
        self,
        in_assembly_file: Path,
        out_object_file: Path,
        config: Config,
    ) -> list[str | Path]:
        """Construct wat2wasm command to assemble given assembly file into object file.

        :param in_assembly_file: Path to assembly file as input
        :param out_object_file: Path to object file as output
        """
        executable = self._resolve_executable(config)
        assert executable

        # fmt: off
        command: list[str | Path] = [
            str(executable),
            str(in_assembly_file),
            *config.assembler.additional_flags,
        ]
        # fmt: on

        if config.assembler.debug_symbols:
            command.append("--debug-names")

        command.extend(("-o", out_object_file))
        return command
