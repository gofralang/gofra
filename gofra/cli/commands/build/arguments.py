from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Literal, assert_never

from libgofra.codegen.config import CodegenConfig
from libgofra.config.model import (
    AssemblerConfig,
    BuildConfig,
    CacheConfig,
    Config,
    LinkerConfig,
    RuntimeConfig,
)
from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.driver.request import CompilationRequest, DriverOutputFormat
from libgofra.features.flags import FeatureFlags
from libgofra.linker.output_format import LinkerOutputFormat
from libgofra.linker.profile import LinkerProfile
from libgofra.linter.config import LintConfig
from libgofra.optimizer.config import OptimizerConfig
from libgofra.targets.target import Target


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

    source_filepath: Path
    output_filepath: Path
    output_format: BuildOutputFormat
    output_file_is_specified: bool  # Internal flag

    include_paths: list[Path]
    definitions: dict[str, str]

    hir: bool
    preprocess_only: bool
    call_graph_only: bool

    verbose: bool
    show_commands: bool

    target: Target

    lint_config: LintConfig

    build_cache_dir: Path
    delete_build_cache: bool

    executable_entry_point: str

    cli_debug_user_friendly_errors: bool

    runtime_array_oob_checks: bool

    linker_profile: LinkerProfile
    linker_additional_flags: list[str]
    linker_libraries: list[str]
    linker_libraries_search_paths: list[Path]
    linker_backend: Literal["gnu-ld", "apple-ld"] | None
    linker_resolve_libraries_with_pkgconfig: bool
    linker_executable: Path | None

    debug_symbols: bool
    optimizer: OptimizerConfig

    assembler_flags: list[str]

    codegen_config: CodegenConfig

    features: FeatureFlags

    def to_compilation_request(self) -> CompilationRequest:
        return CompilationRequest(
            config=self.to_config(),
            source_filepath=self.source_filepath,
            include_paths=self.include_paths,
            definitions=dict(self.definitions),
            output_filepath=self.output_filepath,
            output_format=DriverOutputFormat(self.output_format),
        )

    def to_config(self) -> Config:
        return Config(
            target=self.target,
            linter=self.lint_config,
            codegen=self.codegen_config,
            features=self.features,
            optimizer=self.optimizer,
            build=BuildConfig(
                entry_point=self.executable_entry_point,
            ),
            runtime=RuntimeConfig(
                oob_checks=self.runtime_array_oob_checks,
            ),
            linker=LinkerConfig(
                profile=self.linker_profile,
                additional_flags=self.linker_additional_flags,
                libraries=self.linker_libraries,
                libraries_search_paths=self.linker_libraries_search_paths,
                backend=self.linker_backend,
                resolve_libraries_with_pkgconfig=self.linker_resolve_libraries_with_pkgconfig,
                executable=self.linker_executable,
            ),
            assembler=AssemblerConfig(
                additional_flags=self.assembler_flags,
                debug_symbols=self.debug_symbols,
            ),
            cache=CacheConfig(
                build_cache_dir=self.build_cache_dir,
                delete_build_cache=self.delete_build_cache,
            ),
        )
