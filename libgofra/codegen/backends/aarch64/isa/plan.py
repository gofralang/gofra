"""Planning and orchestration of AArch64 LIR emission."""

from dataclasses import dataclass

from libgofra.codegen.abi import AARCH64ABI
from libgofra.codegen.asm import AssemblyWriter
from libgofra.codegen.backends.aarch64.isa.calls import expand_call_arguments
from libgofra.codegen.backends.aarch64.isa.emit import aarch64_emit_lir_block
from libgofra.codegen.backends.aarch64.isa.promote import promote_leaf_parameters
from libgofra.codegen.backends.aarch64.registers import (
    FP_CALLEE_SAVED_POOL,
    FP_CALLER_SAVED_POOL,
    GP_CALLEE_SAVED_POOL,
    GP_CALLER_SAVED_POOL,
    AArch64Register,
)
from libgofra.codegen.common.frame import is_native_function_has_frame
from libgofra.codegen.common.string_pool import StringPool
from libgofra.codegen.config import CodegenConfig
from libgofra.codegen.dwarf.dwarf import DWARF
from libgofra.codegen.lir.lowering import lower_hir_to_lir
from libgofra.codegen.lir.register_allocator import (
    RegisterAssignment,
    RegisterFile,
    assign_block_registers,
)
from libgofra.codegen.lir.types import LIRBlock
from libgofra.codegen.registers import RegisterClass
from libgofra.hir.function import Function
from libgofra.hir.module import Module

AARCH64_REGISTER_FILE: RegisterFile[AArch64Register] = RegisterFile(
    caller_saved={
        RegisterClass.GP: GP_CALLER_SAVED_POOL,
        RegisterClass.FP: FP_CALLER_SAVED_POOL,
    },
    callee_saved={
        RegisterClass.GP: GP_CALLEE_SAVED_POOL,
        RegisterClass.FP: FP_CALLEE_SAVED_POOL,
    },
    register_factory=AArch64Register,
)


@dataclass(slots=True)
class PlannedLIRBlock:
    block: LIRBlock
    assignment: RegisterAssignment[AArch64Register]


@dataclass(slots=True)
class PlannedLIRFunction:
    blocks: list[PlannedLIRBlock]
    callee_saved: set[AArch64Register]
    promoted_parameters: set[str]
    requires_frame: bool


def aarch64_plan_function_lir(  # noqa: PLR0913, PLR0917
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    string_pool: StringPool,
    program: Module,
    function: Function,
    config: CodegenConfig,
) -> PlannedLIRFunction:
    """Lower a function and assign registers before emitting its prologue."""
    lir = lower_hir_to_lir(
        function=function,
        module=program,
        string_pool=string_pool,
        config=config,
    )

    for block in lir.blocks:
        block.instructions = expand_call_arguments(block.instructions, abi)

    promotion = promote_leaf_parameters(lir.blocks, function, abi)
    all_variables_promoted = bool(promotion.promoted) and set(
        function.variables,
    ) == promotion.promoted
    requires_frame = is_native_function_has_frame(
        writer.config,
        function,
    ) and not all_variables_promoted

    blocks: list[PlannedLIRBlock] = []
    callee_saved: set[AArch64Register] = set()
    for block in lir.blocks:
        assignment = assign_block_registers(
            block,
            register_file=AARCH64_REGISTER_FILE,
            use_callee_saved=requires_frame,
            preassigned=promotion.preassigned.get(block.id),
            return_registers={
                RegisterClass.GP: abi.retval_primitive_register,
                RegisterClass.FP: abi.retval_fp_register,
            },
        )
        callee_saved.update(assignment.callee_saved)
        blocks.append(PlannedLIRBlock(block=block, assignment=assignment))

    return PlannedLIRFunction(
        blocks=blocks,
        callee_saved=callee_saved,
        promoted_parameters=promotion.promoted,
        requires_frame=requires_frame,
    )


def aarch64_emit_planned_lir(
    writer: AssemblyWriter,
    planned: PlannedLIRFunction,
    abi: AARCH64ABI,
    function: Function,
    dwarf: DWARF | None = None,
) -> None:
    """Emit a previously planned LIR function."""
    writer.comment_eol(
        f"{function.name} = {function.parameters} -> {function.return_type}",
    )
    for planned_block in planned.blocks:
        aarch64_emit_lir_block(
            writer,
            planned_block.block,
            planned_block.assignment,
            abi,
            function,
            saved_callee_registers=tuple(planned.callee_saved),
            preserve_frame=planned.requires_frame,
            dwarf=dwarf,
        )
