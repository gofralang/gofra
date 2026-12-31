from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


@dataclass
class LinkerConfig:
    libraries: list[str] = field(default_factory=list)
    frameworks: list[str] = field(default_factory=list)

    libraries_search_paths: list[Path] = field(default_factory=list)

    # Executable start function
    # If none - driver will select by its own depending on the platform
    entry_point: str | None = None

    # Automatically resolve libraries search paths via pkg-config, if available
    resolve_libraries_with_pkgconfig: bool = True

    # Any explicit CLI flags that will be propagated to underlying linker command if possible
    additional_flags: list[str] = field(default_factory=list)

    # DCE
    strip_dead_symbols: bool = False

    # Timeout for linker command
    timeout: float = 60.0

    # Remove DWARF/STABS debug information from resulting input files
    strip_debug_info: bool = False

    # Executable that will be used within linker
    # None if left on driver choice to find it
    executable: Path | None = None

    # Override driver that is used to link object files
    # 'auto' means driver is selected based on target
    driver: Literal[
        "auto",
        "apple-ld",
        "gnu-ld",
        "msvc",
    ] = "auto"
