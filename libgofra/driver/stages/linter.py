from libgofra.diagnostics import FatalError
from libgofra.driver.artifact import FrontendArtifact
from libgofra.driver.diagnostics import DiagnosticConsumer
from libgofra.driver.request import CompilationRequest
from libgofra.linter.diagnostics import LintLevel
from libgofra.linter.error import LinterRuleDenied
from libgofra.linter.registry import get_default_registry
from libgofra.linter.runner import LintRunner


def driver_run_linter_stage(
    request: CompilationRequest,
    frontend: FrontendArtifact,
    diag: DiagnosticConsumer,
) -> FrontendArtifact:

    with diag.timer("Linter"):
        runner = LintRunner(
            registry=get_default_registry(),
            config=request.config.linter,
        )
        for mod in frontend.root.visit_dependencies(include_self=True):
            for linter_diag in runner.check(mod):
                if linter_diag.level == LintLevel.DENY:
                    raise FatalError(LinterRuleDenied(linter_diag))
                if not request.config.linter.display_warnings:
                    continue
                diag.warning(linter_diag.message)

    return frontend
