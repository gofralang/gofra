from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import assert_never

from libgofra.config.model import Config
from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.driver.request import CompilationRequest, DriverOutputFormat
from libgofra.linker.output_format import LinkerOutputFormat


@dataclass(frozen=True, slots=True)
class CannotOutputAssemblyFromLinkerError(DiagnosticSpec):
    code = "cannot-output-assembly-from-linker"

    def message(self) -> str:
        return "cannot output assembly from the linker"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ("assembly output must be produced before the linker stage",)

    def help(self) -> str | None:
        return "use an assembly output format that does not require linkage"


class BuildOutputFormat(StrEnum):
    ASSEMBLY = "assembly"
    OBJECT = "object"
    LIBRARY = "library"
    EXECUTABLE = "executable"

    @property
    def needs_assembler(self) -> bool:
        return self != BuildOutputFormat.ASSEMBLY

    @property
    def needs_linkage(self) -> bool:
        return self not in (BuildOutputFormat.ASSEMBLY, BuildOutputFormat.OBJECT)

    def to_linker_output_format(self) -> LinkerOutputFormat:
        match self:
            case BuildOutputFormat.EXECUTABLE:
                return LinkerOutputFormat.EXECUTABLE
            case BuildOutputFormat.LIBRARY:
                return LinkerOutputFormat.LIBRARY
            case BuildOutputFormat.OBJECT:
                return LinkerOutputFormat.OBJECT
            case BuildOutputFormat.ASSEMBLY:
                raise FatalError(CannotOutputAssemblyFromLinkerError())
            case _:
                assert_never(self)


@dataclass(slots=True, frozen=True)
class BuildArguments:
    """Arguments from argument parser provided for build command."""

    config: Config

    source_filepath: Path
    output_filepath: Path
    output_format: BuildOutputFormat

    include_paths: list[Path]
    definitions: dict[str, str]

    verbose: bool
    show_commands: bool

    cli_debug_user_friendly_errors: bool

    def to_compilation_request(self) -> CompilationRequest:
        return CompilationRequest(
            config=self.config,
            source_filepath=self.source_filepath,
            include_paths=self.include_paths,
            definitions=dict(self.definitions),
            output_filepath=self.output_filepath,
            output_format=DriverOutputFormat(self.output_format),
        )
