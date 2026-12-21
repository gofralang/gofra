"""AAPCS64 call convention must work for Apple AAPCS64/System-V AAPCS64."""

from collections.abc import Sequence

from libgofra.codegen.abi import AARCH64ABI
from libgofra.codegen.asm import AssemblyWriter
from libgofra.codegen.backends.aarch64.primitive_instructions import (
    pop_cells_from_stack_into_registers,
)
from libgofra.codegen.backends.aarch64.registers import (
    W0,
    X0,
)
from libgofra.codegen.registers import Register
from libgofra.types._base import Type
from libgofra.types.primitive.floats import F32Type


def aarch64_abi_argument_target_registers(
    abi: AARCH64ABI,
    parameters: Sequence[Type],
) -> list[Register | None]:
    """Allocate (up to 8) integer and (up to 8) FP/GP register names for parameters."""
    targets: list[Register | None] = []
    int_i = 0
    fp_i = 0
    for param_type in parameters:
        if param_type.is_fp:
            if fp_i < len(getattr(abi, "fp_arguments_registers", ())):
                targets.append(abi.fp_arguments_registers[fp_i])
            else:
                targets.append(None)
            fp_i += 1
        else:
            if int_i < len(abi.arguments_64bit_registers):
                targets.append(abi.arguments_64bit_registers[int_i])
            else:
                targets.append(None)
            int_i += 1
    return targets


def load_return_value_from_stack_into_abi_registers(
    abi: AARCH64ABI,
    writer: AssemblyWriter,
    t: Type,
) -> None:
    """Emit code that prepares return value by acquiring it from stack and storing into ABI return value register."""
    if t.is_fp:
        pop_cells_from_stack_into_registers(writer, X0)
        if isinstance(t, F32Type):
            sreg = abi.retval_fp_register.view(32)
            writer.instruction("fmov", f"{sreg}, {W0}")
        else:
            writer.instruction("fmov", f"{abi.retval_fp_register}, {X0}")
        return None

    if t.size_in_bytes <= 0:
        return None  # E.g void, has nothing to return

    if t.size_in_bytes <= 4:
        # Primitive return value as 32 bit (e.g char, bool)
        # directly store into return register (lower 32 bits)
        register = abi.retval_primitive_register.view(32)
        return pop_cells_from_stack_into_registers(writer, register)

    if t.size_in_bytes <= 8:
        # Primitive return value as 64 bit (e.g default int)
        # directly store into return register (full 64 bits)
        register = abi.retval_primitive_register.view(64)
        return pop_cells_from_stack_into_registers(writer, register)

    if t.size_in_bytes <= 16:
        # Composite return value up to 128 bits
        # store two segments as registers where lower bytes are in first register (always 64 bit)
        # and remaining bytes in second register
        registers: set[Register] = {abi.retval_primitive_register.view(64)}
        remaining_bytes = t.size_in_bytes - 8
        leftover_reg = (
            abi.retval_composite_register.view(32)
            if remaining_bytes <= 4
            else abi.retval_composite_register.view(64)
        )
        registers.add(leftover_reg)
        return pop_cells_from_stack_into_registers(writer, *registers)

    # TODO(@kirillzhosul): Introduce indirect allocation for return types
    msg = f"Indirect allocation required for return type {t}! Not implemented in AARCH64 codegen!"
    raise NotImplementedError(msg)
