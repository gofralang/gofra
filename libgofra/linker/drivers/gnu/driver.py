import platform
from collections.abc import Iterable, Sequence
from pathlib import Path
from shlex import split
from shutil import which
from typing import TYPE_CHECKING, override

from gofra.cli.output import cli_message
from libgofra.driver.diagnostics import DiagnosticSink
from libgofra.linker.drivers.base import LinkerDriver
from libgofra.linker.output_format import LinkerOutputFormat
from libgofra.targets.target import Target

if TYPE_CHECKING:
    from libgofra.config.model import Config


class GNULinkerDriver(LinkerDriver):
    @property
    @override
    def name(self) -> str:
        return "gnu-ld"

    @override
    def is_supported(self, target: Target) -> bool:
        """Check is given target supported by that linker driver."""
        return target.operating_system == "Linux" and target.architecture == "AMD64"

    @property
    @override
    def default_executable(self) -> Path:
        if platform.system() == "Darwin" and (
            ld := _try_find_macos_cross_compilation_driver()
        ):
            return ld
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

        target_format = "elf64-x86-64"

        entry_point = config.linker.entry_point
        if entry_point is None:
            entry_point = "_start"

        if output_format != LinkerOutputFormat.EXECUTABLE:
            # TODO(@kirillzhosul, @stepanzubkov): -shared / -dll
            msg = "GNU linker non-executables format is not implemented yet"
            raise NotImplementedError(msg)

        if config.linker.frameworks:
            msg = "GNU linker rejects frameworks (MacOS only)"
            raise NotImplementedError(msg)

        flags: list[str | Path] = []
        flags.extend(("-b", target_format))
        for flag in config.linker.additional_flags:
            flags.extend(split(flag))

        if config.linker.libraries:
            flags.extend(f"-l{library}" for library in config.linker.libraries)

        if libraries_search_paths:
            flags.extend(f"-L{p}" for p in libraries_search_paths)

        if entry_point:
            flags.extend(("-e", entry_point))

        flags.append("--no-export-dynamic")

        if config.linker.strip_debug_info:
            flags.append("--strip-debug")

        # Treat warnings as errors
        flags.append("--fatal-warnings")

        # Do not insert legacy (or not so) fields
        flags.append("--disable-linker-version")

        return [executable, *objects, "-o", output, *flags]


def _try_find_macos_cross_compilation_driver(
    brew_installation_bin: Path = Path("/opt/homebrew/bin/"),
) -> Path | None:
    # MacOS brew workaround for cross-compilation
    # x86_64-linux-gnu-binutils must be installed
    gnu_ld = Path("x86_64-linux-gnu-ld")
    brew_macos_gnu_ld = Path(which(gnu_ld) or brew_installation_bin / gnu_ld)
    if brew_macos_gnu_ld.resolve().exists():
        return brew_macos_gnu_ld

    elf_ld = Path("x86_64-elf-ld")
    brew_macos_elf_ld = Path(which(elf_ld) or brew_installation_bin / elf_ld)
    if brew_macos_elf_ld.resolve().exists():
        # Bare metal ELF linker may be unstable for linux
        # TODO(@kirillzhosul): improper diag message
        cli_message("WARNING", "Using ELF linker as no suitable linker backend found!")
        return brew_macos_elf_ld

    return None
