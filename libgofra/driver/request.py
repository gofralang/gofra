from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import assert_never

from libgofra.config.model import Config
from libgofra.diagnostics import InternalCompilerError
from libgofra.lexer.tokens import TokenLocation
from libgofra.linker.output_format import LinkerOutputFormat


class DriverOutputFormat(StrEnum):
    ASSEMBLY = "assembly"
    OBJECT = "object"
    LIBRARY = "library"
    EXECUTABLE = "executable"

    @property
    def needs_assembler(self) -> bool:
        return self != DriverOutputFormat.ASSEMBLY

    @property
    def needs_linkage(self) -> bool:
        return self not in (DriverOutputFormat.ASSEMBLY, DriverOutputFormat.OBJECT)

    def to_linker_output_format(self) -> LinkerOutputFormat:
        match self:
            case DriverOutputFormat.EXECUTABLE:
                return LinkerOutputFormat.EXECUTABLE
            case DriverOutputFormat.LIBRARY:
                return LinkerOutputFormat.LIBRARY
            case DriverOutputFormat.OBJECT:
                return LinkerOutputFormat.OBJECT
            case DriverOutputFormat.ASSEMBLY:
                msg = (
                    "linker stage was invoked with output format ASSEMBLY: "
                    "pipeline must stop after codegen"
                )
                raise InternalCompilerError(msg)
            case _:
                assert_never(self)


@dataclass(slots=True, frozen=True)
class CompilationRequest:
    source_filepath: Path
    include_paths: list[Path]
    definitions: dict[str, str]

    output_filepath: Path
    output_format: DriverOutputFormat

    config: Config

    definitions_location: TokenLocation = field(default_factory=TokenLocation.cli)

    def deps_dir(self, root_artifact_path: Path) -> Path:
        return root_artifact_path.parent / f"{self.source_filepath.stem}$deps"
