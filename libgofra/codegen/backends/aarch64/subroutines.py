"""Assembly abstraction layer that hides declarative assembly OPs into functions that generates that for you."""

from __future__ import annotations

from typing import TYPE_CHECKING

from libgofra.codegen.backends.aarch64.abi_call_convention import (
    aarch64_abi_argument_target_registers,
    load_return_value_from_stack_into_abi_registers,
)
from libgofra.codegen.backends.aarch64.constants import DEFAULT_FUNCTION_ALIGNMENT_BYTES
from libgofra.codegen.backends.aarch64.frame import (
    preserve_callee_frame,
    restore_callee_frame,
)
from libgofra.codegen.backends.aarch64.registers import X9
from libgofra.codegen.common.alignment import is_power_of_two
from libgofra.codegen.common.frame import build_local_variables_frame_offsets
from libgofra.codegen.registers import RegisterClass
from libgofra.types.primitive.floats import F32Type

from .primitive_instructions import (
    push_register_onto_stack,
)
from .stack_local_initializer import (
    write_function_local_stack_variables_initializer,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from libgofra.codegen.abi import AARCH64ABI
    from libgofra.codegen.backends.aarch64.writer import WriterProtocol
    from libgofra.codegen.common.string_pool import StringPool
    from libgofra.codegen.dwarf.dwarf import DWARF
    from libgofra.hir.function import Function
    from libgofra.hir.variable import Variable
    from libgofra.types._base import Type


def function_begin_with_prologue(  # noqa: PLR0913
    writer: WriterProtocol,
    abi: AARCH64ABI,
    string_pool: StringPool,
    *,
    name: str,
    global_name: str | None = None,
    preserve_frame: bool = True,
    is_naked: bool = False,
    local_variables: Mapping[str, Variable[Type]],
    parameters: Sequence[Type],
    dwarf: DWARF | None,
    dwarf_function: Function | None,
) -> None:
    """Begin an function symbol.

    Injects prologue with preparing required state (e.g registers, frame/stack pointers)

    :name: Symbol name of the function (as it is emitted as a label)
    :global_name: Mark that function symbol as global for linker
        (must be the very same symbol as `name`, otherwise it stays local)
    :preserve_frame: If true will preserve function state for proper stack management and return address
    :is_naked: If true the function has no prologue at all, so arguments are not
        pushed onto the operand stack (they are passed in registers per C ABI)
    """
    # TODO: Checkout `BTI` when i have an proper hardware
    # TODO: Checkout PAC because it is suddenly does not work rn

    _emit_header(
        writer,
        label_name=name,
        exported_name=global_name,
        alignment_bytes=writer.config.align_functions_bytes,
        cfi_is_enabled=writer.config.emit_cfi,
    )
    _emit_dwarf_prologue(dwarf, dwarf_function)
    _emit_frame_prologue(writer, local_variables, preserve_frame=preserve_frame)
    _emit_parameter_spill(writer, parameters, abi, is_naked=is_naked)
    _emit_local_initializers(writer, local_variables, string_pool)


def function_return(
    writer: WriterProtocol,
    abi: AARCH64ABI,
    *,
    has_preserved_frame: bool = True,
    return_type: Type,
) -> None:
    """Return from an function.

    Emits proper epilogue to restore required state

    :has_preserved_frame: If true, will restore that to jump out and proper stack management
    """
    load_return_value_from_stack_into_abi_registers(abi, writer, t=return_type)

    if has_preserved_frame:
        restore_callee_frame(writer)

    writer.instruction("ret", "")


def function_end_with_epilogue(  # noqa: PLR0913
    writer: WriterProtocol,
    abi: AARCH64ABI,
    *,
    has_preserved_frame: bool,
    return_type: Type,
    is_early_return: bool,
    dwarf: DWARF | None,
    is_naked: bool = False,
) -> None:
    """End function with proper epilogue.

    Epilogue is required to proper restore required state (e.g registers, frame/stack pointers)
    and possibly cleanup.

    :has_preserved_frame: If true, will restore that to jump out and proper stack management
    :is_early_return: If true, will not emit end end of procedure symbol (e.g directly early return, not finish)
    """
    if not is_naked:
        function_return(
            writer,
            abi,
            has_preserved_frame=has_preserved_frame,
            return_type=return_type,
        )

    if dwarf:
        dwarf.trace_function_end()
    if not is_early_return and writer.config.emit_cfi:
        writer.directive("cfi_endproc")


def _emit_parameter_spill(
    writer: WriterProtocol,
    parameters: Sequence[Type],
    abi: AARCH64ABI,
    *,
    is_naked: bool,
) -> None:

    if not parameters or is_naked:
        # Naked function has no prologue, so arguments stay in registers (per C ABI)
        # and the naked body reads them directly from there
        return

    # Mapping must match ABI argument register allocation.
    param_sources = aarch64_abi_argument_target_registers(abi, parameters)

    for param, src in zip(parameters, param_sources, strict=True):
        if src is None:
            continue
        if src.cls is RegisterClass.FP:
            if isinstance(param, F32Type):
                sreg = src.view(32)
                writer.instruction("fmov", f"{X9.view(32)}, {sreg}")
            else:
                writer.instruction("fmov", f"{X9}, {src}")
            push_register_onto_stack(writer, X9)
        else:
            push_register_onto_stack(writer, src)


def _emit_local_initializers(
    writer: WriterProtocol,
    local_variables: Mapping[str, Variable[Type]],
    string_pool: StringPool,
) -> None:
    """Emit initializers for local variables if required."""
    if not local_variables:
        return
    write_function_local_stack_variables_initializer(
        writer,
        string_pool,
        local_variables=local_variables,
    )


def _emit_frame_prologue(
    writer: WriterProtocol,
    local_variables: Mapping[str, Variable[Type]],
    *,
    preserve_frame: bool,
) -> None:
    """Emit frame allocation if possible (callee frame prologue)."""
    if not preserve_frame:
        assert not local_variables, (
            "Tried to skip preserving frame for function with local variables"
        )
        return
    local_offsets = build_local_variables_frame_offsets(local_variables)
    preserve_callee_frame(writer, local_space_size=local_offsets.local_space_size)


def _emit_dwarf_prologue(
    dwarf: DWARF | None,
    hir_function: Function | None,
) -> None:
    """Emit DWARF information prologue for function if possible."""
    if dwarf is None or hir_function is None:
        return
    dwarf.trace_function_start(hir_function)
    dwarf.trace_source_location(hir_function.defined_at)


def _emit_header(
    writer: WriterProtocol,
    label_name: str,
    exported_name: str | None,
    alignment_bytes: int | None,
    *,
    cfi_is_enabled: bool,
) -> None:
    """Emit general symbol header protocol. (label, directives for subroutine)."""
    if exported_name is not None:
        # Mark that symbol as exported one with given name
        assert exported_name, "Empty exported name"
        writer.directive("globl", exported_name)

    _emit_alignment(writer, alignment_bytes)

    # Internal compiler subroutine name
    writer.label(label_name)

    if cfi_is_enabled:
        writer.directive("cfi_startproc")


def _emit_alignment(
    writer: WriterProtocol,
    alignment_bytes: int | None,
) -> None:
    """Emit directive for function symbol to align by specified amount in bytes.

    If alignment is None, target specific alignment will be selected
    """
    if alignment_bytes is None:
        # Non specified alignment: select target specific one
        alignment_bytes = DEFAULT_FUNCTION_ALIGNMENT_BYTES

    assert alignment_bytes >= 0, "Invalid alignment"
    if alignment_bytes <= 1:
        return  # No alignment requested

    if is_power_of_two(alignment_bytes):
        # p2align is 2^N bytes
        writer.directive("p2align", alignment_bytes.bit_length() - 1)
    else:
        writer.directive("balign", alignment_bytes)
