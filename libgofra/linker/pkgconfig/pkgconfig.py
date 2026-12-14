from collections.abc import Iterable, Sequence
from functools import lru_cache
from pathlib import Path
from shutil import which
from subprocess import DEVNULL, PIPE, run

from libgofra.driver.diagnostics import DiagnosticConsumer


@lru_cache(maxsize=128)
def pkgconfig_get_library_search_paths(
    library: str,
    diag: DiagnosticConsumer | None = None,
) -> list[Path] | None:
    """Get linker library search paths using `pkg-config` (e.g `--libs` yielding -l/-L flags) if it is installed in system."""
    if not which("pkg-config"):
        # `pkg-config` is not installed / misconfigured in system - cannot use that
        return None

    # TODO(@kirillzhosul): logging
    command = ("pkg-config", "--libs", library)
    process = run(
        command,
        text=True,
        check=False,
        stdout=PIPE,
        stderr=DEVNULL,
    )
    if diag:
        diag.command(command)

    linker_flags = process.stdout.split()
    return [
        Path(flag.removeprefix("-L")) for flag in linker_flags if flag.startswith("-L")
    ]


def resolve_library_search_paths(
    explicit_paths: Sequence[Path],
    libraries: Iterable[str],
    *,
    resolve_with_pkgconfig: bool,
    diag: DiagnosticConsumer | None = None,
) -> list[Path]:
    libraries_search_paths = list(explicit_paths)
    if resolve_with_pkgconfig:
        for library in libraries:
            if paths := pkgconfig_get_library_search_paths(library, diag):
                libraries_search_paths += paths

    return libraries_search_paths
