from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from pathlib import Path
from shutil import which
from subprocess import TimeoutExpired, run
from typing import TYPE_CHECKING

from libgofra.driver.diagnostics import DiagnosticConsumer
from libgofra.linker.output_format import LinkerOutputFormat
from libgofra.linker.result import LinkerResult
from libgofra.targets.target import Target

if TYPE_CHECKING:
    from libgofra.config.model import Config


class LinkerDriver(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def is_supported(self, target: Target) -> bool:
        """Check is given target supported by that linker driver."""
        raise NotImplementedError

    @property
    @abstractmethod
    def default_executable(
        self,
    ) -> Path:
        raise NotImplementedError

    def link(  # noqa: PLR0913, PLR0917
        self,
        objects: Iterable[Path],
        output: Path,
        config: "Config",
        output_format: LinkerOutputFormat,
        libraries_search_paths: list[Path],
        diag: DiagnosticConsumer | None = None,
    ) -> LinkerResult:
        command = self._build_command(
            objects,
            output,
            config,
            output_format,
            libraries_search_paths,
            diag=diag,
        )
        try:
            proc = run(
                command,
                check=False,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=config.linker.timeout,
            )
        except TimeoutExpired as e:
            return LinkerResult(
                in_files=objects,
                out_file=output,
                raw_command=command,
                returncode=-1,
                raw_stdout=e.stdout,
                raw_stderr=e.stderr or f"timed out after {e.timeout}s",
                timed_out=True,
            )
        return LinkerResult(
            in_files=objects,
            out_file=output,
            raw_command=command,
            returncode=proc.returncode,
            raw_stdout=proc.stdout,
            raw_stderr=proc.stderr,
        )

    @abstractmethod
    def _build_command(  # noqa: PLR0913, PLR0917
        self,
        objects: Iterable[Path],
        output: Path,
        config: "Config",
        output_format: LinkerOutputFormat,
        libraries_search_paths: list[Path],
        diag: DiagnosticConsumer | None = None,
    ) -> Sequence[str | Path]:
        raise NotImplementedError

    def is_installed(self, config: "Config") -> bool:
        """Check is given assembler driver installed on system."""
        return self._resolve_executable(config) is not None

    def _resolve_executable(self, config: "Config") -> Path | None:
        candidate = config.linker.executable or self.default_executable
        found = which(candidate)

        return Path(found) if found else None
