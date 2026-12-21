from pathlib import Path

from libgofra.driver.artifact import FrontendArtifact
from libgofra.driver.diagnostics import DiagnosticSink
from libgofra.driver.request import CompilationRequest, DriverOutputFormat
from libgofra.frontend.modules.loader import load_module_graph
from libgofra.frontend.runtime_entry import inject_runtime_entry
from libgofra.hir.module import Module
from libgofra.preprocessor.macros import registry_from_raw_definitions


def driver_run_frontend_stage(
    request: CompilationRequest,
    sink: DiagnosticSink,
) -> FrontendArtifact:
    with sink.timer("Frontend (lexer + parser)"):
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
        if request.output_format == DriverOutputFormat.EXECUTABLE:
            inject_runtime_entry(
                module,
                request.include_paths,
                macros=macros,
                config=request.config,
                diagnostics=diagnostics,
            )

    _report_collected_modules(module, request, sink)
    return FrontendArtifact(root=module, diagnostics=diagnostics)


def _report_collected_modules(
    module: Module,
    request: CompilationRequest,
    sink: DiagnosticSink,
) -> None:
    paths = module.flatten_dependencies_paths(include_self=True)
    names = ", ".join(
        str(_display_relative(p, request.source_filepath.parent)) for p in paths
    )
    suffix = "" if len(paths) == 1 else "s"
    sink.info(f"Collected {len(paths)} module{suffix}: {names}")


def _display_relative(path: Path | str, parent: Path) -> str:
    """Display path relative to cwd if possible, else absolute."""
    path = Path(path).resolve()

    try:
        return str(path.relative_to(parent))
    except ValueError:
        return str(path)
