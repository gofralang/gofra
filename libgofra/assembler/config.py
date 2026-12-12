import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


def _max_workers_default() -> int:
    return os.cpu_count() or 4


@dataclass
class AssemblerConfig:
    """Assembler system configuration."""

    # Do not *strip* debug symbols while assembling
    debug_symbols: bool = False

    # Any explicit CLI flags that will be propagated to underlying assembler command if possible
    additional_flags: list[str] = field(default_factory=list)

    # Timeout for each assembler command ran
    timeout: float = 60.0

    # Executable that will be used within assembler
    # None if left on driver choice to find it
    executable: Path | None = None

    # If true
    relative_executable: bool = False

    # Max amount of *threads* / *processes* used in parallel assembler pipeline
    max_workers: int = field(default_factory=_max_workers_default)

    # Override driver that is used to assemble object files
    # 'auto' means driver is selected based on target
    driver: Literal[
        "auto",
        "clang",
        "wabt",
        "llvm-mc",
    ] = "auto"
