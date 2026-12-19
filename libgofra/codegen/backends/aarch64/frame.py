from collections.abc import Mapping

from libgofra.codegen.backends.aarch64.primitive_instructions import (
    push_register_onto_stack,
)
from libgofra.codegen.backends.aarch64.registers import X0
from libgofra.codegen.backends.aarch64.writer import WriterProtocol
from libgofra.codegen.common.frame import build_local_variables_frame_offsets
from libgofra.hir.variable import Variable
from libgofra.types._base import Type

# Size of frame head (FP, LR registers)
FRAME_HEAD_SIZE = 8 * 2


def preserve_callee_frame(
    writer: WriterProtocol,
    local_space_size: int,
) -> None:
    """Save callee LR and FP registers on stack as frame head.

    Preserving FP (frame-pointer) is required for restoring SP to initial pointer (as may modified in other functions) when function ends so others can override that garbage in *memory*
    Preserving LR (link-register) is required for jumping into another functions via branch-with-link (BL) as that will overwrite LR with new value, but in that case we can restore that.
    """
    assert FRAME_HEAD_SIZE % 16 == 0, (
        f"Frame head must be aligned by 16 bytes, got {FRAME_HEAD_SIZE}"
    )

    frame_size = FRAME_HEAD_SIZE + local_space_size
    assert frame_size % 16 == 0, (
        f"Frame in total must be aligned by 16 bytes, got {frame_size}"
    )

    assert local_space_size < (2**12), (
        f"Cannot locate current local frame without relocation, auto relocation is not implemented [lsp: {local_space_size}]"
    )
    if writer.config.dwarf_emit_cfi:
        writer.directive("cfi_def_cfa", "sp", 0)
    writer.instruction("sub", f"SP, SP, #{frame_size}")
    if writer.config.dwarf_emit_cfi:
        writer.directive("cfi_def_cfa_offset", frame_size)

    if local_space_size <= 504:
        writer.instruction("stp", f"X29, X30, [SP, #{local_space_size}]")
    else:
        writer.instruction("mov", f"X16, #{local_space_size}")
        writer.instruction("add", "X16, SP, X16")
        writer.instruction("stp", "X29, X30, [X16]")

    fp_offset = frame_size - local_space_size
    lr_offset = frame_size - local_space_size - 8
    if writer.config.dwarf_emit_cfi:
        writer.directive("cfi_offset", "x29", -fp_offset)
        writer.directive("cfi_offset", "x30", -lr_offset)

    writer.instruction("add", f"X29, SP, #{local_space_size}")
    if writer.config.dwarf_emit_cfi:
        writer.directive("cfi_def_cfa_register", "x29")


def restore_callee_frame(writer: WriterProtocol) -> None:
    """Restore preserved by callee frame.

    Read more in: `preserve_callee_frame`
    """
    assert FRAME_HEAD_SIZE % 16 == 0, "Frame head must be aligned by 16 bytes"
    writer.instruction("mov", "SP, X29")
    writer.instruction("ldp", f"X29, X30, [SP], #{FRAME_HEAD_SIZE}")


def push_local_variable_address_from_frame_offset(
    writer: WriterProtocol,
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
