from collections.abc import Iterable
from pathlib import Path

from libgofra.config.model import Config
from libgofra.diagnostics import FatalError
from libgofra.driver.diagnostics import DiagnosticConsumer
from libgofra.linker.errors.linker_failure import LinkerFailure
from libgofra.linker.output_format import LinkerOutputFormat
from libgofra.linker.pkgconfig.pkgconfig import resolve_library_search_paths
from libgofra.linker.result import LinkerResult

from .registry import find_driver_from_config


def link_object_files(
    objects: Iterable[Path],
    output: Path,
    output_format: LinkerOutputFormat,
    *,
    config: Config,
    diag: DiagnosticConsumer | None = None,
) -> LinkerResult:
    """Link given objects into another object (executable / library)."""
    driver = find_driver_from_config(config=config)
    libraries_search_paths = resolve_library_search_paths(
        config.linker.libraries_search_paths,
        config.linker.libraries,
        resolve_with_pkgconfig=config.linker.resolve_libraries_with_pkgconfig,
        diag=diag,
    )

    # TODO(@kirillzhosul): logging
    result = driver.link(
        objects=objects,
        config=config,
        output=output,
        output_format=output_format,
        libraries_search_paths=libraries_search_paths,
        diag=diag,
    )
    if not result.ok:
        raise FatalError(LinkerFailure(result))
    return result
