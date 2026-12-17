"""Assembly abstraction layer that hides declarative assembly OPs into functions that generates that for you."""

from __future__ import annotations

from typing import TYPE_CHECKING

from libgofra.codegen.backends.amd64.frame import (
    preserve_callee_frame,
    restore_callee_frame,
)
from libgofra.codegen.backends.amd64.registers import RAX
from libgofra.codegen.common.frame import build_local_variables_frame_offsets
from libgofra.codegen.registers import RegisterClass
from libgofra.types._base import Type
from libgofra.types.primitive.floats import F32Type
from libgofra.types.primitive.integers import I64Type
from libgofra.types.primitive.void import VoidType

from .assembly import (
    amd64_abi_argument_target_registers,
    pop_cells_from_stack_into_registers,
    push_register_onto_stack,
)
from .stack_local_initializer import (
    write_function_local_stack_variables_initializer,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from libgofra.codegen.backends.amd64._context import AMD64CodegenContext
    from libgofra.hir.variable import Variable
    from libgofra.types._base import Type


def function_begin_with_prologue(  # noqa: PLR0913
    context: AMD64CodegenContext,
    *,
    function_name: str,
    as_global_linker_symbol: bool,
    preserve_frame: bool,
    is_naked: bool = False,
    arguments_count: int,
    parameter_types: Sequence[Type] | None = None,
    local_variables: Mapping[str, Variable[Type]],
) -> None:
    """Begin an function symbol with prologue with preparing required (like stack-pointer).

    TODO(@kirillzhosul, @stepanzubkov): Review alignment for executable sections.
    """
    offsets = build_local_variables_frame_offsets(local_variables)
    if as_global_linker_symbol:
        context.fd.write(f".global {function_name}\n")

    context.fd.write(f"{function_name}:\n")

    if preserve_frame:
        preserve_callee_frame(context, offsets.local_space_size)

    if arguments_count and not is_naked:
        # Naked function has no prologue, so arguments stay in registers (per C ABI)
        # and the naked body reads them directly from there
        parameters = parameter_types or [I64Type() for _ in range(arguments_count)]
        sources = amd64_abi_argument_target_registers(
            context,
            parameters[:arguments_count],
        )

        for param, source in zip(parameters, sources, strict=False):
            if source is None:
                continue
            if source.cls is RegisterClass.FP:
                if isinstance(param, F32Type):
                    context.write(f"movd %{source}, %eax")
                else:
                    context.write(f"movq %{source}, %rax")
                push_register_onto_stack(context, RAX)
            else:
                push_register_onto_stack(context, source)

    write_function_local_stack_variables_initializer(
        context,
        local_variables=local_variables,
    )


def function_end_with_epilogue(
    context: AMD64CodegenContext,
    *,
    has_preserved_frame: bool,
    execution_trap_instead_return: bool = False,
    return_type: Type,
) -> None:
    """Functions epilogue at the end. Restores required fields (like stack-pointer)."""
    abi = context.abi
    if not isinstance(return_type, VoidType):
        if return_type.size_in_bytes > 16:
            msg = "Tried to return value which size in bytes requires indirect return register, NIP!"
            raise ValueError(msg)
        assert return_type.size_in_bytes <= 8, return_type
        pop_cells_from_stack_into_registers(
            context,
            abi.retval_primitive_register,
        )
        if getattr(return_type, "is_fp", False):
            context.write("movq %rax, %xmm0")

    if has_preserved_frame:
        restore_callee_frame(context)

    if execution_trap_instead_return:
        context.write("int3")
    else:
        context.write("retq")
