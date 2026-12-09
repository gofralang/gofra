"""LLVM MC assembler driver.

`llvm-mc` is the command-line frontend to LLVM's MC layer.

Requires `llvm-mc` on PATH
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from subprocess import CompletedProcess, run
from typing import TYPE_CHECKING, Final, override

from libgofra.assembler.drivers._driver_protocol import AssemblerDriverProtocol
from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.targets.apple_sdk import resolve_macos_sdk_version

if TYPE_CHECKING:
    from collections.abc import Sequence

    from libgofra.targets.target import Target


@dataclass(frozen=True, slots=True)
class LLVMMcNotFoundError(DiagnosticSpec):
    code = "llvm-mc-not-found"

    def message(self) -> str:
        return "`llvm-mc` (from LLVM) was not found on PATH"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (
            (
                "install LLVM: `brew install llvm`, `apt install llvm`, "
                "or use the system LLVM package"
            ),
        )

    def help(self) -> str | None:
        return "install LLVM, or use the `clang`/`as` assembler driver instead"


@dataclass(frozen=True, slots=True)
class UnsupportedLLVMMcTargetError(DiagnosticSpec):
    code = "unsupported-llvm-mc-target"

    target_triplet: str

    def message(self) -> str:
        return (
            f"`llvm-mc` does not have a known LLVM triple for target "
            f"'{self.target_triplet}'"
        )

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (
            (
                "add the missing triplet mapping in "
                "`LLVMMcAssemblerDriver._llvm_triple_from_target`"
            ),
        )

    def help(self) -> str | None:
        return "use another assembler driver for this target"


class LLVMMcAssemblerDriver(AssemblerDriverProtocol):
    """Assembler driver backed by `llvm-mc` (LLVM MC layer)."""

    LLVM_MC_EXECUTABLE_NAME: Final = "llvm-mc"

    @property
    @override
    def name(self) -> str:
        return "llvm-mc"

    @classmethod
    def find_tool_path(cls) -> Path | None:
        path = shutil.which(cls.LLVM_MC_EXECUTABLE_NAME)
        return Path(path) if path else None

    @classmethod
    @override
    def is_supported(cls, target: Target) -> bool:
        return target.architecture in ("ARM64", "AMD64")

    @classmethod
    @override
    def is_installed(cls) -> bool:
        return cls.find_tool_path() is not None

    @override
    def assemble(
        self,
        target: Target,
        in_assembly_file: Path,
        out_object_file: Path,
        *,
        debug_information: bool,
        flags: Sequence[str],
    ) -> CompletedProcess[bytes]:
        command = self._compose_assembler_command(
            target=target,
            in_assembly_file=in_assembly_file,
            out_object_file=out_object_file,
            debug_information=debug_information,
            flags=flags,
        )
        return run(
            command,
            check=False,
            capture_output=False,
            timeout=None,
        )

    @classmethod
    def _compose_assembler_command(  # noqa: PLR0913
        cls,
        target: Target,
        in_assembly_file: Path,
        out_object_file: Path,
        *,
        debug_information: bool,
        flags: Sequence[str],
        executable: Path | None = None,
    ) -> list[str]:
        """Compose the `llvm-mc` command to assemble an object file."""
        exe = executable or cls.find_tool_path()
        if exe is None:
            raise FatalError(LLVMMcNotFoundError())

        triple = cls._llvm_triple_from_target(target)

        command: list[str] = [
            str(exe),
            f"-triple={triple}",
            "-filetype=obj",
            str(in_assembly_file),
            *flags,
            "-o",
            str(out_object_file),
        ]
        if debug_information:
            command.append("-g")
        return command

    @classmethod
    def _llvm_triple_from_target(cls, target: Target) -> str:
        """Translate a Gofra target triplet into an LLVM triple.

        Most of our triplets already match LLVM, but a few aliases need
        mapping (e.g. `amd64` -> `x86_64`).
        """
        match target.triplet:
            case "arm64-apple-darwin":
                sdk = resolve_macos_sdk_version()
                min = f"{sdk.min_major}.{sdk.min_minor}" if sdk else "11.0"  # noqa: A001
                return f"arm64-apple-macos{min}"
            case "amd64-apple-darwin":
                sdk = resolve_macos_sdk_version()
                min = f"{sdk.min_major}.{sdk.min_minor}" if sdk else "11.0"  # noqa: A001
                return f"x86_64-apple-macos{min}"
            case "amd64-unknown-linux":
                return "x86_64-unknown-linux-gnu"
            case "amd64-unknown-windows":
                return "x86_64-pc-windows-msvc"
            case _:
                raise FatalError(
                    UnsupportedLLVMMcTargetError(target_triplet=target.triplet),
                )
