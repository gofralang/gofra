"""Assembler module to assemble programs in Gofra language into executables."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

from libgofra.assembler.errors.assembler_failure import AssemblerFailure
from libgofra.diagnostics import FatalError

from .registry import find_driver_from_config

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from libgofra.assembler.result import AssemblyResult
    from libgofra.config.model import Config


def assemble_object_files(
    file_pairs: Iterable[tuple[Path, Path]],
    config: Config,
) -> list[AssemblyResult]:
    """Assemble given assembly files into object files using assembler driver.

    You supposed to handle errors by assembler via returned process information
    Submits process jobs via threadpool executor, and result is list of these processes

    Configuration (debug info, flags) applied to all of the pairs given

    :param file_pairs: Iterable of tuple pair (in_assembly_path, out_object_file)
    """
    driver = find_driver_from_config(config)
    max_workers = config.assembler.max_workers

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        results = list(
            executor.map(lambda p: driver.assemble(*p, config=config), file_pairs),
        )

    if failures := [r for r in results if not r.ok]:
        raise FatalError(AssemblerFailure(failures))
    return results
