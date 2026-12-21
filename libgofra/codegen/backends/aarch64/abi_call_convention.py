"""AAPCS64 call convention must work for Apple AAPCS64/System-V AAPCS64."""

from collections.abc import Sequence
from typing import Literal

from libgofra.codegen.abi import AARCH64ABI
from libgofra.codegen.backends.aarch64.primitive_instructions import (
    drop_stack_slots,
    jump_to_subroutine,
    pop_cells_from_stack_into_registers,
    push_register_onto_stack,
)
from libgofra.codegen.backends.aarch64.registers import (
    AARCH64_STACK_ALIGNMENT,
    SP,
    W0,
    X0,
)
from libgofra.codegen.backends.aarch64.writer import WriterProtocol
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


def function_abi_call_by_symbol(  # noqa: PLR0913
    writer: WriterProtocol,
    abi: AARCH64ABI,
    *,
    name: str,
    parameters: Sequence[Type],
    return_type: Type,
    call_convention: Literal["apple_aapcs64"],
) -> None:
    """Call an function using C ABI (Gofra native and C-FFI both uses C-ABI).

    As Gofra under the hood uses C call convention for functions, this simplifies differences between C and Gofra calls.

    Uses Branch-With-Link (BL) instruction to `jump` into an function and passing Link-Register (LR, x30 on AARCH64) to callee
    Passes arguments before function call with C call convention (e.g via registers and stack depending on arguments byte size and type),
    Restores single return value if requested from retval register.

    Most of the call logic is covered into function own prologue, which unpacks arguments and stores callee stack frame
    """
    # Branch with link to call a subroutine with loading arguments and and acquire retval
    # TODO(@kirillzhosul): Research refactoring with using calling-convention system (e.g for system calls (syscall/cffi/fast-call convention))

    assert call_convention == "apple_aapcs64"
    _load_arguments_for_abi_call_into_registers_from_stack(writer, abi, parameters)
    jump_to_subroutine(writer, name)
    # Callee reads stack-passed arguments but does not pop them, so the caller
    # releases the whole argument area after the call.
    if parameters:
        drop_stack_slots(writer, slots_count=len(parameters))
    _load_return_value_from_abi_registers_into_stack(writer, abi, t=return_type)


def load_return_value_from_stack_into_abi_registers(
    abi: AARCH64ABI,
    writer: WriterProtocol,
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


def _load_arguments_for_abi_call_into_registers_from_stack(
    writer: WriterProtocol,
    abi: AARCH64ABI,
    parameters: Sequence[Type],
) -> None:
    """Load register-passed arguments from the operand stack into ABI registers.

    Arguments live on the operand stack in declaration order, so argument `i`
    is located at `[SP + (len(parameters) - 1 - i) * stack alignment]`.
    Arguments which do not fit into registers stay on the stack and are read
    by the callee prologue.
    """
    if not parameters:
        return  # Has nothing to pass (e.g empty parameter signature)

    targets = aarch64_abi_argument_target_registers(abi, parameters)
    arguments_count = len(parameters)

    for index, (target, param_type) in enumerate(
        zip(targets, parameters, strict=True),
    ):
        if target is None:
            continue

        offset = (arguments_count - 1 - index) * AARCH64_STACK_ALIGNMENT
        address = f"[{SP}, #{offset}]" if offset else f"[{SP}]"

        if param_type.is_fp:
            bits = 32 if param_type.size_in_bytes <= 4 else 64
            writer.instruction("ldr", f"{target.view(bits)}, {address}")
            continue

        assert param_type.size_in_bytes > 0
        if param_type.size_in_bytes <= 4:
            writer.instruction("ldr", f"{target.view(32)}, {address}")
            continue
        if param_type.size_in_bytes <= 8:
            writer.instruction("ldr", f"{target.view(64)}, {address}")
            continue

        msg = f"Composite param register spill required for param type {param_type}! Not implemented in AARCH64 codegen!"
        raise NotImplementedError(msg)


def _load_return_value_from_abi_registers_into_stack(
    writer: WriterProtocol,
    abi: AARCH64ABI,
    t: Type,
) -> None:
    """Emit code that loads return value by acquiring it from subroutine ABI call registers and spilling onto stack."""
    if t.is_fp:
        if isinstance(t, F32Type):
            sreg = abi.retval_fp_register.view(32)
            writer.instruction("fmov", f"W0, {sreg}")
        else:
            writer.instruction("fmov", f"X0, {abi.retval_fp_register}")
        return push_register_onto_stack(writer, X0)

    if t.size_in_bytes <= 0:
        return None  # E.g void, has nothing in return

    if t.size_in_bytes == 1:
        # TODO: Workaround for booleans, must be resolved?
        # TODO: Must `and w0, w8, #0x1` on load
        writer.instruction("and", "X0, X0, #0xFF")  # extend LEA bits
        writer.instruction("str", f"X0, [SP, -{AARCH64_STACK_ALIGNMENT}]!")
        return None

    if t.size_in_bytes <= 4:
        # Primitive return value as 32 bit (e.g char, bool)
        # directly load from return register (lower 32 bits)
        return push_register_onto_stack(writer, abi.retval_primitive_register.view(32))

    if t.size_in_bytes <= 8:
        # Primitive return value as 64 bit (e.g default int)
        # directly load from return register (full 64 bits)
        return push_register_onto_stack(writer, abi.retval_primitive_register.view(64))
    if t.size_in_bytes <= 16:
        # Composite return value up to 128 bits
        # load two segments as registers where lower bytes are in first register (always 64 bit)
        # and remaining bytes in second register
        push_register_onto_stack(writer, abi.retval_primitive_register.view(64))
        remaining_bytes = t.size_in_bytes - 8
        leftover_reg = (
            abi.retval_composite_register.view(32)
            if remaining_bytes <= 4
            else abi.retval_composite_register.view(64)
        )
        return push_register_onto_stack(writer, leftover_reg)

    # TODO(@kirillzhosul): Introduce indirect allocation for return types
    msg = f"Indirect allocation required for return type {t}! Not implemented in AARCH64 codegen!"
    raise NotImplementedError(msg)
