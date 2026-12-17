from libgofra.driver.artifact import ExecutableArtifact, LibraryArtifact, ObjectArtifact
from libgofra.driver.diagnostics import DiagnosticSink
from libgofra.driver.request import CompilationRequest, DriverOutputFormat
from libgofra.linker.linker import link_object_files


def driver_run_linker_stage(
    request: CompilationRequest,
    artifact: ObjectArtifact,
    sink: DiagnosticSink,
) -> ExecutableArtifact | LibraryArtifact | None:
    if not request.output_format.needs_linkage:
        return None

    with sink.timer("Linker"):
        result = link_object_files(
            config=request.config,
            objects=artifact.modules_objects.values(),
            output=request.output_filepath,
            output_format=request.output_format.to_linker_output_format(),
            sink=sink,
        )
        sink.command(result.raw_command)

    if request.output_format == DriverOutputFormat.EXECUTABLE:
        return ExecutableArtifact(
            executable_path=request.output_filepath,
            objects=artifact,
            diagnostics=artifact.diagnostics,
        )

    return LibraryArtifact(
        library_path=request.output_filepath,
        objects=artifact,
        diagnostics=artifact.diagnostics,
    )
