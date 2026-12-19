"""AARCH64 local stack variable initialization."""

from __future__ import annotations

from typing import TYPE_CHECKING, assert_never

from libgofra.codegen.backends.aarch64.primitive_instructions import (
    AddressingMode,
    get_address_of_label,
    pop_cells_from_stack_into_registers,
    push_integer_onto_stack,
)
from libgofra.codegen.backends.aarch64.registers import W0, X0, X16, X29, XZR
from libgofra.codegen.common.frame import build_local_variables_frame_offsets
from libgofra.codegen.common.initializer import (
    InitializerStorePlan,
    parse_initializer,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from libgofra.codegen.backends.aarch64.writer import WriterProtocol
    from libgofra.codegen.common.string_pool import StringPool
    from libgofra.hir.variable import Variable
    from libgofra.types._base import Type


VERBOSE_INITIALIZER_PLAN = True


def write_function_local_stack_variables_initializer(
    writer: WriterProtocol,
    string_pool: StringPool,
    *,
    local_variables: Mapping[str, Variable[Type]],
) -> None:
    local_offsets = build_local_variables_frame_offsets(local_variables)
    for variable in local_variables.values():
        if variable.initial_value is None:
            continue
        current_offset = local_offsets.offsets[variable.name]

        plan = parse_initializer(variable.initial_value, variable.type)
        if VERBOSE_INITIALIZER_PLAN:
            writer.comment_eol(f"Stack init plan for {variable.name} ({variable.type})")

        _apply_initializer_plan(
            writer,
            string_pool,
            plan,
            current_offset,
        )


def _apply_initializer_plan(
    writer: WriterProtocol,
    string_pool: StringPool,
    plan: tuple[InitializerStorePlan, ...],
    base_offset: int,
) -> None:
    assert base_offset > 0
    for store in plan:
        if VERBOSE_INITIALIZER_PLAN:
            writer.comment_eol(store.kind)

        if store.kind == "int":
            _set_local_numeric_var_immediate(
                writer,
                store.int_value if store.int_value is not None else 0,
                store.size,
                base_offset - store.offset,
            )
        elif store.kind == "string_ptr":
            assert store.string_value is not None
            static_blob_sym = string_pool.add(store.string_value)
            get_address_of_label(
                writer,
                X0,
                static_blob_sym,
                mode=AddressingMode.PAGE,
            )
            writer.instruction(
                "str",
                f"X0, [X29, -{base_offset - store.offset}]",
            )
        elif store.kind == "padding":
            continue
        elif store.kind == "fill":
            for i in range(store.fill_count):
                _set_local_numeric_var_immediate(
                    writer,
                    store.fill_value,
                    store.size,
                    base_offset - (store.offset + store.size * i),
                )
        else:
            assert_never(store.kind)


def _set_local_numeric_var_immediate(
    writer: WriterProtocol,
    value: int,
    size_in_bytes: int,
    offset: int,
) -> None:
    """Set immediate numeric value for local variable at given offset. Respects memory store instructions."""
    assert 0 < size_in_bytes <= 8, "Too big type to store into"
    bits = 32 if size_in_bytes <= 4 else 64

    scratch_register = XZR.view(bits) if value == 0 else X0.view(bits)

    if scratch_register in (X0, W0):
        if value.bit_length() <= 16:
            writer.instruction("mov", f"{scratch_register}, #{value}")
        else:
            push_integer_onto_stack(writer, value)
            pop_cells_from_stack_into_registers(writer, X0)

    if offset <= 256:
        # Near as single instruction
        writer.instruction("stur", f"{scratch_register}, [{X29}, -{offset}]")
    else:
        writer.instruction("mov", f"{X16}, {X29}")
        writer.instruction("sub", f"{X16}, {X16}, #{offset}")
        writer.instruction("str", f"{scratch_register}, [{X16}]")
