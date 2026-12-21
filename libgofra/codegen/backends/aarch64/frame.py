from collections.abc import Mapping, Sequence

from libgofra.codegen.asm import AssemblyWriter
from libgofra.codegen.backends.aarch64.primitive_instructions import (
    push_register_onto_stack,
)
from libgofra.codegen.backends.aarch64.registers import (
    X0,
    AArch64Register,
)
from libgofra.codegen.common.alignment import align_to_highest_size
from libgofra.codegen.common.frame import build_local_variables_frame_offsets
from libgofra.hir.variable import Variable
from libgofra.types._base import Type

# Size of frame head (FP, LR registers)
FRAME_HEAD_SIZE = 8 * 2


def preserve_callee_frame(
    writer: AssemblyWriter,
    local_space_size: int,
    saved_registers: Sequence[AArch64Register] = (),
) -> None:
    """Save callee LR and FP registers on stack as frame head.

    Preserving FP (frame-pointer) is required for restoring SP to initial pointer (as may modified in other functions) when function ends so others can override that garbage in *memory*
    Preserving LR (link-register) is required for jumping into another functions via branch-with-link (BL) as that will overwrite LR with new value, but in that case we can restore that.
    """
    assert FRAME_HEAD_SIZE % 16 == 0, (
        f"Frame head must be aligned by 16 bytes, got {FRAME_HEAD_SIZE}"
    )
    saved_space = align_to_highest_size(len(saved_registers) * 8)
    frame_size = FRAME_HEAD_SIZE + local_space_size + saved_space
    assert frame_size % 16 == 0, (
        f"Frame in total must be aligned by 16 bytes, got {frame_size}"
    )

    if writer.config.emit_cfi:
        writer.directive("cfi_def_cfa", "sp", 0)
    if frame_size <= 4095:
        writer.instruction("sub", f"SP, SP, #{frame_size}")
    else:
        writer.instruction("mov", f"X16, #{frame_size}")
        writer.instruction("sub", "SP, SP, X16")
    if writer.config.emit_cfi:
        writer.directive("cfi_def_cfa_offset", frame_size)

    head_offset = saved_space + local_space_size
    if head_offset <= 504:
        writer.instruction("stp", f"X29, X30, [SP, #{head_offset}]")
    else:
        writer.instruction("mov", f"X16, #{head_offset}")
        writer.instruction("add", "X16, SP, X16")
        writer.instruction("stp", "X29, X30, [X16]")

    # Saved registers live at the bottom of the frame.
    _save_callee_saved_registers(writer, saved_registers)

    fp_offset = frame_size - head_offset
    lr_offset = fp_offset - 8
    if writer.config.emit_cfi:
        writer.directive("cfi_offset", "x29", -fp_offset)
        writer.directive("cfi_offset", "x30", -lr_offset)

    if head_offset <= 4095:
        writer.instruction("add", f"X29, SP, #{head_offset}")
    else:
        writer.instruction("mov", f"X16, #{head_offset}")
        writer.instruction("add", "X29, SP, X16")
    if writer.config.emit_cfi:
        writer.directive("cfi_def_cfa_register", "x29")


def _save_callee_saved_registers(
    writer: AssemblyWriter,
    saved_registers: Sequence[AArch64Register],
) -> None:
    for index, register in enumerate(saved_registers):
        writer.instruction("str", f"{register}, [SP, #{index * 8}]")


def _restore_callee_saved_registers(
    writer: AssemblyWriter,
    saved_registers: Sequence[AArch64Register],
) -> None:
    for index, register in enumerate(saved_registers):
        writer.instruction("ldr", f"{register}, [SP, #{index * 8}]")


def restore_callee_frame(
    writer: AssemblyWriter,
    saved_registers: Sequence[AArch64Register] = (),
) -> None:
    """Restore preserved by callee frame.

    Read more in: `preserve_callee_frame`
    """
    assert FRAME_HEAD_SIZE % 16 == 0, "Frame head must be aligned by 16 bytes"
    _restore_callee_saved_registers(writer, saved_registers)
    writer.instruction("mov", "SP, X29")
    writer.instruction("ldp", f"X29, X30, [SP], #{FRAME_HEAD_SIZE}")


def push_local_variable_address_from_frame_offset(
    writer: AssemblyWriter,
    local_variables: Mapping[str, Variable[Type]],
    local_variable: str,
) -> None:
    # Calculate negative offset from X29
    current_offset = build_local_variables_frame_offsets(local_variables).offsets[
        local_variable
    ]

    writer.instruction("mov", "X0, X29")
    writer.instruction("sub", f"X0, X0, #{current_offset}")
    push_register_onto_stack(writer, register=X0)
