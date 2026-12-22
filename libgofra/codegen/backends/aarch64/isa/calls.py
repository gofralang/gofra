"""AArch64 call, syscall and argument setup helpers."""

from collections import Counter

from libgofra.codegen.abi import AARCH64ABI
from libgofra.codegen.asm import AssemblyWriter
from libgofra.codegen.backends.aarch64.abi_call_convention import (
    aarch64_abi_argument_target_registers,
)
from libgofra.codegen.backends.aarch64.isa.moves import is_same_register
from libgofra.codegen.backends.aarch64.primitive_instructions import drop_stack_slots
from libgofra.codegen.backends.aarch64.registers import X0
from libgofra.codegen.lir.register_allocator import RegisterAssignment
from libgofra.codegen.lir.types import (
    Call,
    CallIndirect,
    LIRInstr,
    MoveImmediateToRegister,
    MoveToRegister,
    MovImm,
    PushStack,
    RawAsm,
    Syscall,
    instr_uses,
)
from libgofra.codegen.registers import VirtualRegister
from libgofra.diagnostics import InternalCompilerError
from libgofra.types import Type


def expand_call_arguments(
    instructions: list[LIRInstr],
    abi: AARCH64ABI,
) -> list[LIRInstr]:
    """Split calls into per-argument moves and a bare call.

    Doing this before register allocation keeps argument values from being live
    simultaneously: each argument dies as soon as it reaches its ABI location,
    so calls with more arguments than allocatable registers still compile.
    """
    expanded: list[LIRInstr] = []
    for ins in instructions:
        match ins:
            case Call(
                target=target,
                args=args,
                dst=dst,
                param_types=param_types,
                return_type=return_type,
            ):
                stack_arguments = _emit_argument_setup(
                    expanded,
                    abi,
                    args,
                    param_types,
                )
                expanded.append(
                    Call(
                        target=target,
                        args=(),
                        dst=dst,
                        param_types=(),
                        return_type=return_type,
                        stack_arguments=stack_arguments,
                    ),
                )
            case CallIndirect(
                target=pointer,
                args=args,
                dst=dst,
                param_types=param_types,
                return_type=return_type,
            ):
                stack_arguments = _emit_argument_setup(
                    expanded,
                    abi,
                    args,
                    param_types,
                )
                expanded.append(
                    CallIndirect(
                        target=pointer,
                        args=(),
                        dst=dst,
                        param_types=(),
                        return_type=return_type,
                        stack_arguments=stack_arguments,
                    ),
                )
            case _:
                expanded.append(ins)
    return _fold_constant_argument_moves(expanded)


def _fold_constant_argument_moves(instructions: list[LIRInstr]) -> list[LIRInstr]:
    """Fold `MovImm` + `MoveToRegister` into a direct immediate load."""
    definitions: dict[int, int] = {}
    use_counts: Counter[int] = Counter()
    for index, ins in enumerate(instructions):
        if isinstance(ins, MovImm):
            definitions[ins.dst.index] = index
        for value in instr_uses(ins):
            use_counts[value.index] += 1

    replacements: dict[int, LIRInstr] = {}
    removals: set[int] = set()
    for index, ins in enumerate(instructions):
        if not isinstance(ins, MoveToRegister):
            continue
        definition_index = definitions.get(ins.src.index)
        if definition_index is None or use_counts[ins.src.index] != 1:
            continue
        if any(
            isinstance(instructions[between], (Call, CallIndirect, Syscall, RawAsm))
            for between in range(definition_index + 1, index)
        ):
            # The target ABI register may be clobbered by an intervening call.
            continue
        definition = instructions[definition_index]
        assert isinstance(definition, MovImm)
        replacements[definition_index] = MoveImmediateToRegister(
            target=ins.target,
            imm=definition.imm,
            bits=ins.bits,
        )
        removals.add(index)

    return [
        replacements.get(index, ins)
        for index, ins in enumerate(instructions)
        if index not in removals
    ]


def _emit_argument_setup(
    out: list[LIRInstr],
    abi: AARCH64ABI,
    args: tuple[VirtualRegister, ...],
    param_types: tuple[Type, ...],
) -> int:
    targets = aarch64_abi_argument_target_registers(abi, list(param_types))
    assert len(args) == len(param_types) == len(targets), (
        f"ABI arg mismatch: {len(args)} args, {len(param_types)} types, "
        f"{len(targets)} targets"
    )

    stack_arguments = 0
    for arg, target, param_type in zip(args, targets, param_types, strict=True):
        if target is None:
            # Push in declaration order: the last stack argument ends up on top,
            # matching how the callee prologue reads them from its frame.
            out.append(PushStack(src=arg))
            stack_arguments += 1
            continue
        bits = 32 if param_type.size_in_bytes <= 4 else 64
        out.append(MoveToRegister(src=arg, target=target, bits=bits))
    return stack_arguments


def emit_syscall(  # noqa: PLR0913, PLR0917
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    dst: VirtualRegister | None,
    args: tuple[VirtualRegister, ...],
    arg_count: int,
    alloc_register: RegisterAssignment,
) -> None:
    assert len(args) == arg_count + 1, (
        f"SYSCALL expects {arg_count + 1} srcs (number + args), got {len(args)}"
    )
    number = args[0]
    rest = args[1:]
    num_reg = str(abi.syscall_number_register)
    writer.instruction("mov", f"{num_reg}, {alloc_register(number)}")
    for arg, target in zip(rest, abi.syscall_arguments_registers, strict=False):
        writer.instruction("mov", f"{target}, {alloc_register(arg)}")
    writer.instruction("svc", "#0x80")
    writer.instruction("cneg", f"{X0}, {X0}, cs")
    if dst is not None:
        writer.instruction("mov", f"{alloc_register(dst)}, {X0}")


def emit_call(  # noqa: PLR0913
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    *,
    name: str,
    args: list[VirtualRegister],
    param_types: tuple[Type, ...],
    return_type: Type | None,
    retval: VirtualRegister | None,
    alloc_register: RegisterAssignment,
    stack_arguments: int = 0,
) -> None:
    # Arguments are prepared before the call by `expand_call_arguments`.
    assert not args
    assert not param_types

    writer.instruction("bl", name)

    if stack_arguments:
        drop_stack_slots(writer, slots_count=stack_arguments)

    if retval is not None and return_type is not None:
        move_retval_to_vreg(writer, abi, retval, return_type, alloc_register)


def emit_call_indirect(  # noqa: PLR0913
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    *,
    ptr: VirtualRegister,
    args: list[VirtualRegister],
    param_types: tuple[Type, ...],
    return_type: Type | None,
    retval: VirtualRegister | None,
    alloc_register: RegisterAssignment,
    stack_arguments: int = 0,
) -> None:
    # Arguments are prepared before the call by `expand_call_arguments`.
    assert not args
    assert not param_types

    writer.instruction("blr", f"{alloc_register(ptr)}")

    if stack_arguments:
        drop_stack_slots(writer, slots_count=stack_arguments)

    if retval is not None and return_type is not None:
        move_retval_to_vreg(writer, abi, retval, return_type, alloc_register)


def move_retval_to_vreg(
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    retval: VirtualRegister,
    return_type: Type,
    alloc_register: RegisterAssignment,
) -> None:
    dst = alloc_register(retval)
    if return_type.is_fp:
        bits = 32 if return_type.size_in_bytes <= 4 else 64
        source = abi.retval_fp_register.view(bits)
        if is_same_register(dst.view(bits), source):
            return
        writer.instruction(
            "fmov",
            f"{dst.view(bits)}, {source}",
        )
        return
    if return_type.size_in_bytes <= 4:
        source = abi.retval_primitive_register.view(32)
        if is_same_register(dst.view(32), source):
            return
        writer.instruction(
            "mov",
            f"{dst.view(32)}, {source}",
        )
        return
    if return_type.size_in_bytes <= 8:
        source = abi.retval_primitive_register.view(64)
        if is_same_register(dst.view(64), source):
            return
        writer.instruction(
            "mov",
            f"{dst.view(64)}, {source}",
        )
        return
    msg = f"Indirect return not implemented for {return_type}"
    raise InternalCompilerError(msg)
