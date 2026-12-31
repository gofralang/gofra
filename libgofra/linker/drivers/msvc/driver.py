from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, override

from libgofra.diagnostics import InternalCompilerError
from libgofra.driver.diagnostics import DiagnosticSink
from libgofra.linker.drivers.base import LinkerDriver
from libgofra.linker.output_format import LinkerOutputFormat
from libgofra.targets.target import Target

if TYPE_CHECKING:
    from libgofra.config.model import Config


class MsvcLinkerDriver(LinkerDriver):
    """MSVC `link.exe`: PE/COFF linker with MSVC-compatible flags."""

    @property
    @override
    def name(self) -> str:
        return "MSVC"

    @override
    def is_supported(self, target: Target) -> bool:
        return target.operating_system == "Windows" and target.architecture in (
            "AMD64",
            "ARM64",
        )

    @property
    @override
    def default_executable(self) -> Path:
        return Path("link.exe")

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
        if not executable:
            msg = (
                "Cannot resolve link.exe executable "
                "(install Visual Studio Build Tools: "
                "`winget install Microsoft.VisualStudio.2022.BuildTools`)"
            )
            raise InternalCompilerError(msg)

        if output_format == LinkerOutputFormat.OBJECT:
            # link.exe cannot merge objects (no `-r` equivalent)
            msg = "link.exe cannot produce relocatable object files"
            raise NotImplementedError(msg)

        if config.linker.frameworks:
            msg = "MSVC linker rejects frameworks (MacOS only)"
            raise NotImplementedError(msg)

        _machine: dict[str, str] = {
            "AMD64": "X64",
            "ARM64": "ARM64",
        }
        flags: list[str | Path] = [
            "/NOLOGO",
            "/WX",
            f"/MACHINE:{_machine[config.target.architecture]}",
            f"/OUT:{output}",
        ]

        if output_format == LinkerOutputFormat.LIBRARY:
            flags.append("/DLL")
        else:
            entry = config.linker.entry_point or "_start"
            flags.extend(("/SUBSYSTEM:CONSOLE", f"/ENTRY:{entry}"))

        flags.append("/OPT:REF" if config.linker.strip_dead_symbols else "/OPT:NOREF")

        flags.extend(f"/LIBPATH:{p}" for p in dict.fromkeys(libraries_search_paths))

        libraries = config.linker.libraries.copy()
        if "kernel32" not in libraries:
            libraries.append("kernel32")

        flags.extend(self._library_file(lib) for lib in dict.fromkeys(libraries))

        flags.extend(config.linker.additional_flags)

        return [executable, *objects, *flags]

    @staticmethod
    def _library_file(library: str) -> str:
        return library if library.lower().endswith(".lib") else f"{library}.lib"
