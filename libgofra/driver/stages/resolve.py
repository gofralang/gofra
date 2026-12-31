from libgofra.diagnostics import Diagnostics
from libgofra.driver.artifact import FrontendArtifact
from libgofra.driver.diagnostics import DiagnosticSink
from libgofra.driver.request import CompilationRequest
from libgofra.resolve import resolve_module_operators


def driver_run_resolve_stage(
    request: CompilationRequest,
    frontend: FrontendArtifact,
    sink: DiagnosticSink,
) -> FrontendArtifact:
    """Expand syntactic HIR placeholders into concrete operators.

    Runs right after the frontend so every following stage (semantic,
    typecheck, linter, optimizer, codegen) sees the same fully lowered
    operators the parser used to produce directly.
    """
    with sink.timer("Frontend (resolve)"):
        diagnostics = Diagnostics()
        for mod in frontend.root.visit_dependencies(include_self=True):
            diagnostics.extend(resolve_module_operators(mod, request.config))

        frontend.diagnostics.extend(diagnostics)

    return frontend
