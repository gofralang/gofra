from abc import ABC, abstractmethod
from pathlib import Path
from shutil import which
from subprocess import TimeoutExpired, run
from typing import TYPE_CHECKING

from libgofra.assembler.result import AssemblyResult
from libgofra.targets.target import Target

if TYPE_CHECKING:
    from libgofra.config.model import Config


class AssemblerDriver(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def is_supported(self, target: Target) -> bool:
        """Check is given target supported by that assembler driver."""
        raise NotImplementedError

    @property
    @abstractmethod
    def default_executable(
        self,
    ) -> str:
        raise NotImplementedError

    def is_installed(self, config: "Config") -> bool:
        """Check is given assembler driver installed on system."""
        return self._resolve_executable(config) is not None

    def assemble(
        self,
        in_assembly_file: Path,
        out_object_file: Path,
        config: "Config",
    ) -> AssemblyResult:
        """Call assembler as an process to assemble given assembly file into object file.

        :param in_assembly_file: Path to assembly file as input
        :param out_object_file: Path to object file as output
        :param config: General config
        """
        command = self._build_command(
            in_assembly_file,
            out_object_file,
            config,
        )
        try:
            proc = run(
                command,
                check=False,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=config.assembler.timeout,
            )
        except TimeoutExpired as e:
            return AssemblyResult(
                in_file=in_assembly_file,
                out_file=out_object_file,
                raw_command=command,
                returncode=-1,
                raw_stdout=e.stdout,
                raw_stderr=e.stderr or f"timed out after {e.timeout}s",
                timed_out=True,
            )
        return AssemblyResult(
            in_file=in_assembly_file,
            out_file=out_object_file,
            raw_command=command,
            returncode=proc.returncode,
            raw_stdout=proc.stdout,
            raw_stderr=proc.stderr,
        )

    @abstractmethod
    def _build_command(
        self,
        in_assembly_file: Path,
        out_object_file: Path,
        config: "Config",
    ) -> list[str | Path]:
        raise NotImplementedError

    def _resolve_executable(self, config: "Config") -> Path | None:
        candidate = config.assembler.executable or self.default_executable
        found = which(candidate)

        return Path(found) if found else None
