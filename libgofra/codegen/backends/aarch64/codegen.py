"""Core AARCH64 MacOS codegen."""

from __future__ import annotations

from typing import IO, TYPE_CHECKING, override

from libgofra.codegen.abi import AARCH64ABI
from libgofra.codegen.abi.getter import get_aarch64_abi
from libgofra.codegen.backends.aarch64.executable_entry_point import (
    aarch64_program_entry_point,
)
from libgofra.codegen.backends.aarch64.instruction_set import (
    aarch64_function_instruction_set,
)
from libgofra.codegen.backends.aarch64.lir_instruction_set import (
    aarch64_function_instruction_set_via_lir,
)
from libgofra.codegen.backends.aarch64.peephole_isa_optimizer import (
    peephole_isa_optimizer_pass,
)
from libgofra.codegen.backends.aarch64.static_data_section import (
    aarch64_data_section,
)
from libgofra.codegen.backends.aarch64.subroutines import (
    function_begin_with_prologue,
    function_end_with_epilogue,
)
from libgofra.codegen.backends.aarch64.writer import (
    AARCH64BufferedWriterImplementation,
    WriterProtocol,
)
from libgofra.codegen.backends.base import CodeGeneratorBackend
from libgofra.codegen.common.frame import is_native_function_has_frame
from libgofra.codegen.common.mangling import mangle_hir_symbol_name
from libgofra.codegen.dwarf.dwarf import DWARF
from libgofra.codegen.sections import SectionType
from libgofra.diagnostics import Diagnostics, Severity
from libgofra.diagnostics.model import Diagnostic
from libgofra.driver.diagnostics import NullDiagnosticSink
from libgofra.hir.function import Visibility
from libgofra.hir.operator import OperatorType
from libgofra.platforms.darwin.sdk import get_macos_deployment_version

if TYPE_CHECKING:
    from libgofra.codegen.common.string_pool import StringPool
    from libgofra.codegen.config import CodegenConfig
    from libgofra.hir.function import Function
    from libgofra.hir.module import Module
    from libgofra.targets.target import Target


class AARCH64CodegenBackend(CodeGeneratorBackend[AARCH64ABI]):
    dwarf: DWARF | None = None

    def __init__(
        self,
        target: Target,
        module: Module,
        fd: IO[str],
        diagnostics: Diagnostics,
        config: CodegenConfig,
    ) -> None:
        super().__init__(target, module, fd, diagnostics, config)

        self.writer = AARCH64BufferedWriterImplementation(
            fd,
            config,
            target,
        )

        if config.dwarf_emit_locations or config.dwarf_emit_dies:
            self.dwarf = DWARF(self.writer, unit_path=self.module.path)

    @override
    def _resolve_abi(self, target: Target) -> AARCH64ABI:
        return get_aarch64_abi(target)

    @override
    def emit(self) -> None:
        """AARCH64 code generation backend."""
        # Executable section with instructions only (pure_instructions)
        #
        self._emit_build_version()

        self.writer.section(SectionType.INSTRUCTIONS)

        for function in self.module.executable_functions:
            if function == self.module.entry_point_ref:
                function.attrs.visibility = Visibility.PUBLIC
                function.attrs.mangle = False

            function_define_with_instruction_set(
                self.writer,
                self.abi,
                self.string_pool,
                self.module,
                function,
                dwarf=self.dwarf,
                config=self.config,
            )

        if self.module.entry_point_ref:
            aarch64_program_entry_point(
                self.writer,
                self.abi,
                self.string_pool,
                system_entry_point_name=self.config.system_entry_point_name,
                entry_point=self.module.entry_point_ref,
                target=self.target,
                dwarf=self.dwarf,
            )
        aarch64_data_section(self.writer, self.string_pool, self.module.variables)

        if self.config.peephole_isa_optimizer:
            peephole_isa_optimizer_pass(self.writer)

        if self.dwarf and self.config.dwarf_emit_dies:
            self.dwarf.write_full_dwarf_sections(self.module)

        if self.target.operating_system == "Darwin":
            self.writer.directive("subsections_via_symbols")

        self.writer.full_buffer_flush()

    def _emit_build_version(self) -> None:
        if self.target.operating_system != "Darwin":
            return

        sdk = get_macos_deployment_version(
            sink=NullDiagnosticSink(),  # TODO(@kirillzhosul): silent
        )
        if not sdk:
            self.diagnostics.report(
                Diagnostic(
                    code="macos-sdk-resolver",
                    severity=Severity.WARNING,
                    message="Cannot resolve MacOS SDK version: build_version directive skipped!",
                ),
            )

            return

        self.writer.raw_instruction(
            f".build_version macos, {sdk.min.major}, {sdk.min.minor} "
            f"sdk_version {sdk.sdk.major}, {sdk.sdk.minor}",
        )


def function_define_with_instruction_set(  # noqa: PLR0913, PLR0917
    writer: WriterProtocol,
    abi: AARCH64ABI,
    string_pool: StringPool,
    module: Module,
    function: Function,
    dwarf: DWARF | None,
    config: CodegenConfig,
) -> None:
    """Define all executable functions inside final executable with their executable body respectfully.

    Provides an prolog and epilogue.
    """
    has_frame = is_native_function_has_frame(writer.config, function)

    label = mangle_hir_symbol_name(function)
    function_begin_with_prologue(
        writer,
        abi,
        string_pool,
        name=label,
        local_variables=function.variables,
        # Must be the very same symbol as the emitted label, otherwise
        # the assembler declares a global symbol which is never defined
        # and the real one stays local (e.g not exported from a dylib)
        global_name=label if function.is_public else None,
        preserve_frame=has_frame,
        is_naked=function.attrs.naked,
        parameters=function.parameter_types,
        dwarf=dwarf,
        dwarf_function=function,
    )

    if config.use_lir and lir_supports(function):
        aarch64_function_instruction_set_via_lir(
            writer,
            abi,
            string_pool,
            module,
            function,
            config=config,
        )
    else:
        aarch64_function_instruction_set(
            writer,
            abi,
            string_pool,
            module,
            function,
            config=config,
            dwarf=dwarf,
        )

    # TODO(@kirillzhosul): This is included even after explicit return after end
    function_end_with_epilogue(
        writer,
        abi,
        has_preserved_frame=has_frame,
        return_type=function.return_type,
        is_early_return=False,
        dwarf=dwarf,
        is_naked=function.attrs.naked,
    )


def lir_supports(function: Function) -> bool:
    for op in function.operators:
        match op.type:
            case (
                OperatorType.PUSH_INTEGER
                | OperatorType.PUSH_FLOAT
                | OperatorType.FUNCTION_RETURN
                | OperatorType.STACK_DROP
                | OperatorType.STACK_SWAP
                | OperatorType.STACK_COPY
                | OperatorType.STATIC_TYPE_CAST
                | OperatorType.CONDITIONAL_ELSE
                | OperatorType.CONDITIONAL_DO
                | OperatorType.CONDITIONAL_FOR
                | OperatorType.CONDITIONAL_IF
                | OperatorType.CONDITIONAL_WHILE
                | OperatorType.CONDITIONAL_END
                | OperatorType.COMPARE_EQUALS
                | OperatorType.COMPARE_GREATER
                | OperatorType.COMPARE_GREATER_EQUALS
                | OperatorType.COMPARE_LESS
                | OperatorType.COMPARE_LESS_EQUALS
                | OperatorType.COMPARE_NOT_EQUALS
                | OperatorType.PUSH_VARIABLE_ADDRESS
                | OperatorType.PUSH_VARIABLE_VALUE
                | OperatorType.MEMORY_VARIABLE_READ
                | OperatorType.MEMORY_VARIABLE_WRITE
                | OperatorType.BITWISE_AND
                | OperatorType.BITWISE_OR
                | OperatorType.BITWISE_XOR
                | OperatorType.SHIFT_LEFT
                | OperatorType.SHIFT_RIGHT
                | OperatorType.LOGICAL_AND
                | OperatorType.LOGICAL_NOT
                | OperatorType.LOGICAL_OR
                | OperatorType.ARITHMETIC_PLUS
                | OperatorType.ARITHMETIC_MINUS
                | OperatorType.ARITHMETIC_MULTIPLY
                | OperatorType.ARITHMETIC_DIVIDE
                | OperatorType.COMPILE_TIME_ERROR
                | OperatorType.ARITHMETIC_MODULUS
                | OperatorType.DEBUGGER_BREAKPOINT
                | OperatorType.INLINE_RAW_ASM
                | OperatorType.PUSH_STRING
                | OperatorType.STRUCT_FIELD_OFFSET
                | OperatorType.LOAD_PARAM_ARGUMENT
                | OperatorType.SYSCALL
                #| OperatorType.FUNCTION_CALL
                #| OperatorType.PUSH_FUNCTION_POINTER
                #| OperatorType.FUNCTION_CALL_FROM_STACK_POINTER
            ):
                continue
            case _:
                _ = op.type
                return False
    return True
