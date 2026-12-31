from collections.abc import Iterable, Sequence
from pathlib import Path
from shlex import split
from typing import TYPE_CHECKING, Literal, assert_never, override

from libgofra.driver.diagnostics import DiagnosticSink
from libgofra.linker.drivers.base import LinkerDriver
from libgofra.linker.output_format import LinkerOutputFormat
from libgofra.platforms.darwin import get_macos_deployment_version, get_syslibroot
from libgofra.targets.target import Target

from .architectures import apple_linker_architecture_from_target
from .output_format import (
    AppleLinkerOutputFormat,
    AppleLinkerOutputFormatKindFlag,
)

if TYPE_CHECKING:
    from libgofra.config.model import Config


# TODO(@kirillzhosul): Research `lipo` tool and maybe other ones for Mach-O workflow (nm, otool, lipo, arch, dyld, strip, rebase, dyld_info, as, ar)
# TODO(@kirillzhosul): Add potential use of `-version_details` flag to check for supported architectures


class AppleLinkerDriver(LinkerDriver):
    @property
    @override
    def name(self) -> str:
        return "apple-ld"

    @override
    def is_supported(self, target: Target) -> bool:
        """Check is given target supported by that linker driver."""
        return target.operating_system == "Darwin" and target.architecture in (
            "ARM64",
            "AMD64",
        )

    @property
    @override
    def default_executable(self) -> Path:
        return Path("ld")

    @override
    def _build_command(
        self,
        objects: Iterable[Path],
        output: Path,
        config: "Config",
        output_format: LinkerOutputFormat,
        libraries_search_paths: list[Path],
        sink: DiagnosticSink,
    ) -> Sequence[str | Path]:
        executable = self._resolve_executable(config)
        assert executable

        flags = self._build_additional_linker_flags(
            config,
            output_format,
            libraries_search_paths,
            sink=sink,
        )

        return [executable, *objects, "-o", output, *flags]

    def _build_additional_linker_flags(
        self,
        config: "Config",
        output_format: LinkerOutputFormat,
        libraries_search_paths: list[Path],
        sink: DiagnosticSink,
    ) -> list[str | Path]:
        macho_format = {
            LinkerOutputFormat.LIBRARY: AppleLinkerOutputFormat.SHARED_LIBRARY,
            LinkerOutputFormat.EXECUTABLE: AppleLinkerOutputFormat.EXECUTABLE,
            LinkerOutputFormat.OBJECT: AppleLinkerOutputFormat.OBJECT_FILE,
        }[output_format]
        is_system_library_dependant = macho_format in (
            AppleLinkerOutputFormat.EXECUTABLE,
            AppleLinkerOutputFormat.SHARED_LIBRARY,
        )

        libraries = config.linker.libraries.copy()
        if is_system_library_dependant and "System" not in libraries:
            libraries.append("System")

        sdk = "macosx"
        syslibroot = self._get_syslibroot(sdk, libraries, macho_format, sink)

        apple_sdk_version = get_macos_deployment_version(
            sink=sink,
            libraries=libraries,
            libraries_search_paths=libraries_search_paths,
            use_cache=False,
        )
        architecture = apple_linker_architecture_from_target(config.target)

        entry = config.linker.entry_point
        if entry is None:
            entry = "_start"

        strip_debug_info = config.linker.strip_debug_info
        strip_dead_symbols = config.linker.strip_dead_symbols
        flags: list[str | Path] = []
        flags.extend(("-fatal_warnings", "-arch_errors_fatal"))
        flags.extend(("-warn_duplicate_libraries",))

        format_kind_flags = _get_output_format_kind_flags(
            [AppleLinkerOutputFormatKindFlag.DYNAMIC],
        )
        if libraries:
            flags.extend(f"-l{library}" for library in libraries)

        frameworks = config.linker.frameworks
        for framework in frameworks:
            flags.extend(("-framework", framework))

        if syslibroot:
            flags.extend(("-syslibroot", syslibroot))

        if architecture:
            flags.extend(("-arch", architecture))

        if entry and macho_format == AppleLinkerOutputFormat.EXECUTABLE:
            flags.extend(("-e", entry))

        if strip_dead_symbols and macho_format != AppleLinkerOutputFormat.OBJECT_FILE:
            flags.append("-dead_strip")  # DCE on Linker stage

        if strip_debug_info:
            flags.append("-S")

        for flag in config.linker.additional_flags:
            flags.extend(split(flag))

        if libraries_search_paths:
            flags.extend(f"-L{p}" for p in libraries_search_paths)

        flags.append(_get_output_format_flag(macho_format))
        flags.extend(format_kind_flags)

        if apple_sdk_version:
            flags.extend(
                (
                    "-platform_version",
                    apple_sdk_version.target,
                    str(apple_sdk_version.min),
                    str(apple_sdk_version.sdk),
                ),
            )

        return flags

    def _get_syslibroot(
        self,
        sdk: str,
        libraries: list[str],
        macho_format: AppleLinkerOutputFormat,
        sink: DiagnosticSink,
    ) -> Path | None:
        return (
            get_syslibroot(sdk=sdk, sink=sink)
            if self._syslibroot_is_required(libraries, macho_format)
            else None
        )

    def _syslibroot_is_required(
        self,
        libraries: Iterable[str],
        output_format: AppleLinkerOutputFormat,
    ) -> bool:
        """Syslibroot is not required for relocatable objects, but is needed for executables and dylibs."""
        if output_format == AppleLinkerOutputFormat.OBJECT_FILE:
            return False
        return bool(libraries)


def _get_output_format_flag(
    output_format: AppleLinkerOutputFormat,
) -> Literal[
    "-execute",
    "-dylib",
    "-bundle",
    "-r",
    "-dylinker",
]:
    """Translate `AppleLinkerOutputFormat` into LD CLI flag."""
    match output_format:
        case AppleLinkerOutputFormat.EXECUTABLE:
            return "-execute"
        case AppleLinkerOutputFormat.SHARED_LIBRARY:
            return "-dylib"
        case AppleLinkerOutputFormat.BUNDLE:
            return "-bundle"
        case AppleLinkerOutputFormat.OBJECT_FILE:
            return "-r"
        case AppleLinkerOutputFormat.DYLINKER:
            return "-dylinker"
        case _:
            assert_never(output_format)


def _get_output_format_kind_flags(
    output_format_kinds: Iterable[AppleLinkerOutputFormatKindFlag],
) -> set[Literal["-static", "-preload", "-dynamic"]]:
    """Translate `AppleLinkerOutputFormatKindFlag` into LD CLI flags."""
    flags: set[Literal["-static", "-preload", "-dynamic"]] = set()
    for kind in output_format_kinds:
        match kind:
            case AppleLinkerOutputFormatKindFlag.DYNAMIC:
                flags.add("-dynamic")
            case AppleLinkerOutputFormatKindFlag.STATIC:
                flags.add("-static")
            case AppleLinkerOutputFormatKindFlag.PRELOAD:
                flags.add("-preload")
            case _:
                assert_never(kind)
    return flags
