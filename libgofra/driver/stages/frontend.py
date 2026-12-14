from pathlib import Path

from libgofra.driver.artifact import FrontendArtifact
from libgofra.driver.diagnostics import DiagnosticConsumer
from libgofra.driver.request import CompilationRequest
from libgofra.frontend.modules.loader import load_module_graph
from libgofra.hir.module import Module
from libgofra.preprocessor.macros import registry_from_raw_definitions


def driver_run_frontend_stage(
    request: CompilationRequest,
    diag: DiagnosticConsumer,
) -> FrontendArtifact:
    with diag.timer("Frontend (lexer + parser)"):
        macros = registry_from_raw_definitions(
            location=request.definitions_location,
            definitions=request.definitions,
        ).inject_propagated_defaults(target=request.config.target)

        module, diagnostics = load_module_graph(
            request.source_filepath,
            request.include_paths,
            macros=macros,
            config=request.config,
        )

    _report_collected_modules(module, request, diag)
    return FrontendArtifact(root=module, diagnostics=diagnostics)


def _report_collected_modules(
    module: Module,
    request: CompilationRequest,
    diag: DiagnosticConsumer,
) -> None:
    paths = module.flatten_dependencies_paths(include_self=True)
    names = ", ".join(
        str(_display_relative(p, request.source_filepath.parent)) for p in paths
    )
    suffix = "" if len(paths) == 1 else "s"
    diag.info(f"Collected {len(paths)} module{suffix}: {names}")


def _display_relative(path: Path | str, parent: Path) -> str:
    """Display path relative to cwd if possible, else absolute."""
    path = Path(path).resolve()

    try:
        return str(path.relative_to(parent))
    except ValueError:
        return str(path)
