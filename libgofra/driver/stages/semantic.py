from libgofra.driver.artifact import FrontendArtifact
from libgofra.driver.diagnostics import DiagnosticConsumer
from libgofra.driver.request import CompilationRequest, DriverOutputFormat
from libgofra.semantic.semantic import perform_semantic_validation


def driver_run_semantic_stage(
    request: CompilationRequest,
    frontend: FrontendArtifact,
    diag: DiagnosticConsumer,
) -> FrontendArtifact:
    with diag.timer("Frontend (semantic)"):
        errors = perform_semantic_validation(
            root_module=frontend.root,
            is_executable=request.output_format == DriverOutputFormat.EXECUTABLE,
            entry_point_name=request.executable_entry_point,
        )
        if errors:
            raise errors[0]

    return frontend
