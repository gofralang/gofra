import re
from pathlib import Path
from subprocess import TimeoutExpired, run

from ._version import Version

_BUILD_VERSION_RE = re.compile(
    r"cmd LC_BUILD_VERSION.*?minos\s+(\d+\.\d+(?:\.\d+)?)",
    re.DOTALL,
)
_VERSION_MIN_RE = re.compile(
    r"cmd LC_VERSION_MIN_MACOSX.*?version\s+(\d+\.\d+(?:\.\d+)?)",
    re.DOTALL,
)


def libresolver_try_find_dylib(name: str, search_dirs: list[Path]) -> Path | None:
    for d in search_dirs:
        for path in (f"lib{name}.dylib", f"lib{name}.*.dylib"):
            for p in d.glob(path):
                return p
    return None


def libresolver_minos_of_macho(macho: Path) -> Version | None:
    try:
        out = run(
            ["otool", "-l", str(macho)],  # noqa: S607
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        ).stdout
    except (FileNotFoundError, TimeoutExpired):
        return None

    for rx in (_BUILD_VERSION_RE, _VERSION_MIN_RE):
        if m := rx.search(out):
            return Version.parse(m.group(1))
    return None


def libresolver_resolve_dylibs_from_args(
    libraries: list[str],
    search_dirs: list[Path],
) -> list[Path]:
    return [
        p
        for p in [
            libresolver_try_find_dylib(libname, search_dirs) for libname in libraries
        ]
        if p is not None
    ]


def libresolver_resolve_max_version_from_lib_args(
    libraries: list[str],
    search_dirs: list[Path],
) -> Version | None:
    """Resolve max deployment target version from libraries using configuration arguments."""
    inferred_versions = []
    for macho_lib in libresolver_resolve_dylibs_from_args(libraries, search_dirs):
        lib_version = libresolver_minos_of_macho(macho_lib)
        if lib_version:
            inferred_versions.append(lib_version)

    if not inferred_versions:
        return None

    return max(inferred_versions)
