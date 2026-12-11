from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from libgofra.linker.profile import LinkerProfile


@dataclass
class LinkerConfig:
    profile: LinkerProfile = LinkerProfile.PRODUCTION
    additional_flags: list[str] = field(default_factory=list)
    libraries: list[str] = field(default_factory=list)
    libraries_search_paths: list[Path] = field(default_factory=list)
    backend: Literal["gnu-ld", "apple-ld"] | None = None
    resolve_libraries_with_pkgconfig: bool = True
    executable: Path | None = None

    entry_point: str = "_start"
