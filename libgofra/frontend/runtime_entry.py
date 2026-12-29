"""Implicit runtime entry module for executable builds."""

from pathlib import Path

from libgofra.config.model import Config
from libgofra.diagnostics import Diagnostic, Diagnostics, FatalError, Severity
from libgofra.frontend.import_path_resolver import (
    try_resolve_and_find_real_include_path,
)
from libgofra.frontend.modules.loader import load_module_graph
from libgofra.hir.module import Module
from libgofra.preprocessor.macros import MacrosRegistry

RUNTIME_ENTRY_PATH = Path("runtime/start.gof")
RUNTIME_ENTRY_DEPENDENCY_NAME = "__gofra_start"


def inject_runtime_entry(
    module: Module,
    include_paths: list[Path],
    *,
    macros: MacrosRegistry,
    config: Config,
    diagnostics: Diagnostics,
) -> None:
    """Attach the runtime entry module to an executable root module."""
    if module.entry_point_ref is None:
        return
    if not config.runtime.implicit_runtime_import:
        return

    entry_path = try_resolve_and_find_real_include_path(
        RUNTIME_ENTRY_PATH,
        current_path=Path(),
        search_paths=include_paths,
    )
    if entry_path is None:
        raise FatalError(
            Diagnostic(
                code="runtime-entry-not-found",
                severity=Severity.FATAL,
                message=(
                    f"Cannot find runtime entry module '{RUNTIME_ENTRY_PATH}' "
                    "inside include paths"
                ),
            ),
        )

    resolved_entry_path = entry_path.resolve()
    if any(
        dependency.path.resolve() == resolved_entry_path
        for dependency in module.visit_dependencies(include_self=True)
    ):
        return

    runtime_entry, runtime_diagnostics = load_module_graph(
        entry_path,
        include_paths,
        macros=macros.copy(),
        config=config,
    )
    diagnostics.extend(runtime_diagnostics)
    module.dependencies[RUNTIME_ENTRY_DEPENDENCY_NAME] = runtime_entry
