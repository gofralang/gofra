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
from libgofra.codegen.backends.aarch64.registers import (
    AARCH64_STACK_ALIGNMENT,
    X9,
    X16,
    X17,
    X29,
    AArch64Register,
)
from libgofra.codegen.common.alignment import is_power_of_two
from libgofra.codegen.common.frame import build_local_variables_frame_offsets
from libgofra.codegen.registers import RegisterClass

from .stack_local_initializer import (
    write_function_local_stack_variables_initializer,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from libgofra.codegen.abi import AARCH64ABI
    from libgofra.codegen.asm import AssemblyWriter
    from libgofra.codegen.common.string_pool import StringPool
    from libgofra.codegen.dwarf.dwarf import DWARF
    from libgofra.hir.function import Function
    from libgofra.hir.variable import Variable
    from libgofra.types._base import Type


def function_begin_with_prologue(  # noqa: PLR0913
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    string_pool: StringPool,
    *,
    name: str,
    global_name: str | None = None,
    preserve_frame: bool = True,
    is_naked: bool = False,
    local_variables: Mapping[str, Variable[Type]],
    parameters: Sequence[Type],
    parameter_names: Sequence[str] | None = None,
    promoted_parameters: Collection[str] = (),
    saved_callee_registers: Sequence[AArch64Register] = (),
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
        loaded into local variable slots (they are passed in registers per C ABI)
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
    _emit_frame_prologue(
        writer,
        local_variables,
        preserve_frame=preserve_frame,
        saved_callee_registers=saved_callee_registers,
    )
    _emit_parameters_into_frame(
        writer,
        parameters,
        parameter_names or (),
        local_variables,
        abi,
        is_naked=is_naked,
        promoted_parameters=promoted_parameters,
    )
    _emit_local_initializers(writer, local_variables, string_pool)


def function_return(
    writer: AssemblyWriter,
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
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    *,
    has_preserved_frame: bool,
    return_type: Type,
    is_early_return: bool,
    dwarf: DWARF | None,
    is_naked: bool = False,
    emit_return: bool = True,
) -> None:
    """End function with proper epilogue.

    Epilogue is required to proper restore required state (e.g registers, frame/stack pointers)
    and possibly cleanup.

    :has_preserved_frame: If true, will restore that to jump out and proper stack management
    :is_early_return: If true, will not emit end end of procedure symbol (e.g directly early return, not finish)
    :emit_return: If false, the body already terminated every path (e.g LIR emits `ret` itself)
    """
    if not is_naked and emit_return:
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


def _emit_parameters_into_frame(  # noqa: PLR0913
    writer: AssemblyWriter,
    parameters: Sequence[Type],
    parameter_names: Sequence[str],
    local_variables: Mapping[str, Variable[Type]],
    abi: AARCH64ABI,
    *,
    is_naked: bool,
    promoted_parameters: Collection[str] = (),
) -> None:
    """Store incoming parameters directly into their local variable slots.

    Register-passed parameters are taken from ABI registers. Stack-passed
    parameters are read from the caller argument area at positive offsets from
    the frame pointer (the caller keeps them on the stack in declaration order,
    so the last stack parameter is the topmost one).
    """
    if not parameters or is_naked:
        # Naked function has no prologue, so arguments stay in registers (per C ABI)
        # and the naked body reads them directly from there
        return

    assert len(parameter_names) == len(parameters), (
        "Parameter names must match parameter types"
    )

    offsets = build_local_variables_frame_offsets(local_variables).offsets
    param_sources = aarch64_abi_argument_target_registers(abi, parameters)
    stack_arguments_count = sum(1 for source in param_sources if source is None)
    stack_index = 0

    for name, param, src in zip(
        parameter_names,
        parameters,
        param_sources,
        strict=True,
    ):
        if name in promoted_parameters:
            # Value lives in its ABI register (leaf promotion), no frame slot.
            continue
        if name == "_":
            # There is no local variable for a wildcard parameter to store into.
            if src is None:
                stack_index += 1
            continue
        if param.size_in_bytes <= 0:
            if src is None:
                stack_index += 1
            continue

        if src is not None:
            assert isinstance(src, AArch64Register)
            if param.size_in_bytes > 8:
                # Invisible-reference convention: the register holds an ADDRESS of
                # the aggregate — copy the whole block into the private frame slot
                # to preserve by-value semantics
                _copy_composite_block_from_pointer_register_into_frame_slot(
                    writer,
                    source=src,
                    offset=offsets[name],
                    size_in_bytes=param.size_in_bytes,
                )
                continue
            _store_register_into_frame_slot(
                writer,
                source=src,
                offset=offsets[name],
                size_in_bytes=param.size_in_bytes,
            )
            continue

        stack_offset = (
            16
            + (stack_arguments_count - 1 - stack_index) * AARCH64_STACK_ALIGNMENT
        )
        if param.size_in_bytes > 8:
            # Same convention for machine-stack-passed composites: the caller pushed
            # an address there; load it into a temporary (X9 — the block-copy helper
            # clobbers X16/X17 itself) and copy the block into the private slot
            writer.instruction("ldr", f"{X9}, [{X29}, #{stack_offset}]")
            _copy_composite_block_from_pointer_register_into_frame_slot(
                writer,
                source=X9,
                offset=offsets[name],
                size_in_bytes=param.size_in_bytes,
            )
            stack_index += 1
            continue

        bits = 32 if param.size_in_bytes <= 4 else 64
        writer.instruction("ldr", f"{X17.view(bits)}, [{X29}, #{stack_offset}]")
        _store_register_into_frame_slot(
            writer,
            source=X17,
            offset=offsets[name],
            size_in_bytes=param.size_in_bytes,
        )
        stack_index += 1


def _copy_composite_block_from_pointer_register_into_frame_slot(
    writer: AssemblyWriter,
    *,
    source: AArch64Register,
    offset: int,
    size_in_bytes: int,
) -> None:
    """Block-copy `size_in_bytes` from `[source]` (pointer) into `X29 - offset` slot.

    Implements the callee side of the composite by-value calling convention: incoming
    register carries the address of the aggregate, while the frame slot receives a
    private copy. Uses IP0/IP1 (X16/X17) as scratch registers, matching surrounding
    prologue conventions.
    """
    assert offset > 0, "Frame slot offsets are counted downwards from X29"
    assert size_in_bytes > 8, size_in_bytes

    writer.instruction("mov", f"{X16}, {X29}")
    writer.instruction("sub", f"{X16}, {X16}, #{offset}")

    chunks, remainder = divmod(size_in_bytes, 8)
    for chunk_idx in range(chunks):
        byte_offset = chunk_idx * 8
        writer.instruction("ldr", f"{X17.view(64)}, [{source}, #{byte_offset}]")
        writer.instruction("str", f"{X17.view(64)}, [{X16}, #{byte_offset}]")

    tail_offset = chunks * 8
    if remainder >= 4:
        writer.instruction("ldr", f"{X17.view(32)}, [{source}, #{tail_offset}]")
        writer.instruction("str", f"{X17.view(32)}, [{X16}, #{tail_offset}]")
        tail_offset += 4
        remainder -= 4
    if remainder >= 2:
        writer.instruction("ldrh", f"{X17.view(32)}, [{source}, #{tail_offset}]")
        writer.instruction("strh", f"{X17.view(32)}, [{X16}, #{tail_offset}]")
        tail_offset += 2
        remainder -= 2
    if remainder == 1:
        writer.instruction("ldrb", f"{X17.view(32)}, [{source}, #{tail_offset}]")
        writer.instruction("strb", f"{X17.view(32)}, [{X16}, #{tail_offset}]")


def _store_register_into_frame_slot(
    writer: AssemblyWriter,
    *,
    source: AArch64Register,
    offset: int,
    size_in_bytes: int,
) -> None:
    """Store a register into `X29 - offset` slot respecting the value width."""
    assert offset > 0, "Frame slot offsets are counted downwards from X29"

    bits = 32 if size_in_bytes <= 4 else 64
    register = source.view(bits)

    if source.cls is RegisterClass.FP:
        assert size_in_bytes in (4, 8), size_in_bytes
        near_opcode = "stur"
        far_opcode = "str"
    else:
        near_opcode = {1: "sturb", 2: "sturh", 4: "stur", 8: "stur"}[size_in_bytes]
        far_opcode = {1: "strb", 2: "strh", 4: "str", 8: "str"}[size_in_bytes]

    if offset <= 256:
        writer.instruction(near_opcode, f"{register}, [{X29}, #-{offset}]")
        return

    writer.instruction("mov", f"{X16}, {X29}")
    writer.instruction("sub", f"{X16}, {X16}, #{offset}")
    writer.instruction(far_opcode, f"{register}, [{X16}]")


def _emit_local_initializers(
    writer: AssemblyWriter,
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
    writer: AssemblyWriter,
    local_variables: Mapping[str, Variable[Type]],
    *,
    preserve_frame: bool,
    saved_callee_registers: Sequence[AArch64Register] = (),
) -> None:
    """Emit frame allocation if possible (callee frame prologue)."""
    if not preserve_frame:
        assert not local_variables, (
            "Tried to skip preserving frame for function with local variables"
        )
        return
    local_offsets = build_local_variables_frame_offsets(local_variables)
    preserve_callee_frame(
        writer,
        local_space_size=local_offsets.local_space_size,
        saved_registers=saved_callee_registers,
    )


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
    writer: AssemblyWriter,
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
    writer: AssemblyWriter,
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
