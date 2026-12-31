from __future__ import annotations

from typing import TYPE_CHECKING

from libgofra.driver.layout import BuildLayout
from libgofra.driver.stages.assembler import driver_run_assembler_stage
from libgofra.driver.stages.codegen import driver_run_codegen_stage
from libgofra.driver.stages.frontend import driver_run_frontend_stage
from libgofra.driver.stages.linker import driver_run_linker_stage
from libgofra.driver.stages.linter import driver_run_linter_stage
from libgofra.driver.stages.optimize import driver_run_optimize_stage
from libgofra.driver.stages.resolve import driver_run_resolve_stage
from libgofra.driver.stages.semantic import driver_run_semantic_stage
from libgofra.driver.stages.typecheck import driver_run_typecheck_stage

if TYPE_CHECKING:
    from libgofra.driver.artifact import Artifact
    from libgofra.driver.diagnostics import DiagnosticSink
    from libgofra.driver.request import CompilationRequest


class Driver:
    def __init__(self, request: CompilationRequest, sink: DiagnosticSink) -> None:
        self._request = request
        self._sink = sink
        self._layout = BuildLayout(
            cache_dir=request.config.cache.build_cache_dir,
            output=request.output_filepath,
            target=request.config.target,
        )

    def run(self) -> Artifact:
        request = self._request
        sink = self._sink
        layout = self._layout

        layout.prepare()

        frontend = driver_run_frontend_stage(request, sink)
        if frontend.diagnostics and frontend.diagnostics.has_errors:
            return frontend

        frontend = driver_run_resolve_stage(request, frontend, sink)
        if frontend.diagnostics and frontend.diagnostics.has_errors:
            return frontend

        frontend = driver_run_semantic_stage(request, frontend, sink)
        if frontend.diagnostics and frontend.diagnostics.has_errors:
            return frontend

        frontend = driver_run_typecheck_stage(request, frontend, sink)
        frontend = driver_run_linter_stage(request, frontend, sink)
        frontend = driver_run_optimize_stage(request, frontend, sink)
        assembly = driver_run_codegen_stage(request, layout, frontend, sink)
        if assembly.diagnostics and assembly.diagnostics.has_errors:
            return assembly

        objects = driver_run_assembler_stage(request, layout, assembly, sink)
        linked = driver_run_linker_stage(request, objects, sink)

        return linked or objects

    @property
    def layout(self) -> BuildLayout:
        return self._layout
