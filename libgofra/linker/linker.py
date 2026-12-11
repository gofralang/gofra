from collections.abc import Iterable
from pathlib import Path
from subprocess import PIPE, CompletedProcess, run

from libgofra.config.model import Config
from libgofra.diagnostics import FatalError
from libgofra.linker.command_composer import (
    get_linker_command_composer_backend,
    resolve_linker_command_composer,
)
from libgofra.linker.errors import WasmCannotBeLinked
from libgofra.linker.output_format import LinkerOutputFormat
from libgofra.linker.pkgconfig.pkgconfig import resolve_library_search_paths


def link_object_files(
    objects: Iterable[Path],
    output: Path,
    output_format: LinkerOutputFormat,
    *,
    config: Config,
) -> CompletedProcess[bytes]:
    """Link given objects into another object (executable / library).

    Runs an new process with linker, returns it for high-level checks.
    """
    linker_backend = resolve_linker_command_composer(
        backend=config.linker.backend,
        target=config.target,
    )
    libraries_search_paths = resolve_library_search_paths(
        config.linker.libraries_search_paths,
        config.linker.libraries,
        resolve_with_pkgconfig=config.linker.resolve_libraries_with_pkgconfig,
    )

    if config.target.architecture == "WASM32":
        raise FatalError(WasmCannotBeLinked(config.target))

    if not linker_backend:
        linker_backend = get_linker_command_composer_backend(config.target)

    command = linker_backend(
        objects=objects,
        target=config.target,
        output=output,
        libraries=config.linker.libraries,
        output_format=output_format,
        additional_flags=config.linker.additional_flags,
        libraries_search_paths=libraries_search_paths,
        executable_entry_point_symbol=config.linker.entry_point,
        profile=config.linker.profile,
        linker_executable=config.linker.executable,
        cache_directory=config.cache.build_cache_dir,
    )

    return run(
        command,
        check=False,
        capture_output=False,
        stdout=PIPE,
        shell=False,
    )


# TODO(@kirillzhosul): logging
