from pathlib import Path

from libgofra.codegen import codegen_generate_code
from libgofra.diagnostics import Diagnostics
from libgofra.driver.artifact import AssemblyArtifact, FrontendArtifact
from libgofra.driver.diagnostics import DiagnosticConsumer
from libgofra.driver.layout import BuildLayout
from libgofra.driver.request import CompilationRequest
from libgofra.hir.module import Module


def driver_run_codegen_stage(
    request: CompilationRequest,
    layout: BuildLayout,
    frontend: FrontendArtifact,
    diag: DiagnosticConsumer,
) -> AssemblyArtifact:

    diagnostics = Diagnostics()
    diagnostics.extend(frontend.diagnostics or [])

    modules_assembly = {}
    with diag.timer("Codegen"):
        _emit_module_assembly(request, diagnostics, frontend.root, layout.root_assembly)
        modules_assembly[frontend.root.path] = layout.root_assembly

        for module in frontend.root.visit_dependencies(include_self=False):
            module_assembly_path = layout.module_assembly(module)

            _emit_module_assembly(request, diagnostics, module, module_assembly_path)
            modules_assembly[module.path] = module_assembly_path

    modules_count = len(modules_assembly)
    diag.info(f"Generated {modules_count} assembly files for {modules_count} modules")

    return AssemblyArtifact(
        frontend=frontend,
        modules_assembly=modules_assembly,
        diagnostics=diagnostics,
    )


def _emit_module_assembly(
    request: CompilationRequest,
    diagnostics: Diagnostics,
    module: Module,
    output: Path,
) -> None:
    diagnostics.extend(
        codegen_generate_code(
            output,
            module,
            target=request.config.target,
            config=request.config.codegen,
        ),
    )
