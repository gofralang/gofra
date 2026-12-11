from libgofra.driver.artifact import FrontendArtifact
from libgofra.driver.diagnostics import DiagnosticConsumer
from libgofra.driver.request import CompilationRequest
from libgofra.typecheck import validate_type_safety
from libgofra.typecheck.typechecker import on_lint_warning_suppressed


def driver_run_typecheck_stage(
    request: CompilationRequest,
    frontend: FrontendArtifact,
    diag: DiagnosticConsumer,
) -> FrontendArtifact:
    on_lint_waring = (
        diag.warning
        if request.config.linter.display_warnings
        else on_lint_warning_suppressed
    )
    with diag.timer("Frontend (typechecker)"):
        for mod in frontend.root.visit_dependencies(include_self=True):
            validate_type_safety(mod, on_lint_warning=on_lint_waring)

    return frontend
