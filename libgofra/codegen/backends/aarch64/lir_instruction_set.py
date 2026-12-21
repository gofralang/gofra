from collections.abc import Sequence
from dataclasses import dataclass
from typing import assert_never

from libgofra.codegen.abi import AARCH64ABI
from libgofra.codegen.asm import AssemblyWriter
from libgofra.codegen.backends.aarch64.abi_call_convention import (
    aarch64_abi_argument_target_registers,
)
from libgofra.codegen.backends.aarch64.frame import (
    restore_callee_frame,
)
from libgofra.codegen.backends.aarch64.primitive_instructions import (
    drop_stack_slots,
    mov_imm_to_reg,
)
from libgofra.codegen.backends.aarch64.registers import (
    FP_CALLEE_SAVED_POOL,
    FP_CALLER_SAVED_POOL,
    GP_CALLEE_SAVED_POOL,
    GP_CALLER_SAVED_POOL,
    X0,
    X16,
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
from libgofra.codegen.lir.types import (
    Add,
    And,
    Breakpoint,
    Call,
    CallIndirect,
    CastExtend,
    CastF32ToF64,
    CastF32ToInt,
    CastF64ToF32,
    CastF64ToInt,
    CastIntToF32,
    CastIntToF64,
    CastNormalizeBool,
    CastTruncate,
    Cmp,
    CmpOp,
    Comment,
    Div,
    Jmp,
    Jnz,
    Jz,
    LIRBlock,
    LIRInstr,
    Load,
    Mod,
    MoveToRegister,
    MovFrameAddr,
    MovImm,
    MovLabelAddr,
    Mul,
    Nop,
    Not,
    Or,
    PopStack,
    PushStack,
    RawAsm,
    Ret,
    Shl,
    Shr,
    SourceLocation,
    Store,
    Sub,
    Syscall,
    Xor,
)
from libgofra.codegen.registers import RegisterClass, VirtualRegister
from libgofra.diagnostics import InternalCompilerError
from libgofra.hir.function import Function
from libgofra.hir.module import Module
from libgofra.types import Type
from libgofra.types.primitive.floats import F32Type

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
    assignment: RegisterAssignment


@dataclass(slots=True)
class PlannedLIRFunction:
    blocks: list[PlannedLIRBlock]
    callee_saved: set[AArch64Register]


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

    blocks: list[PlannedLIRBlock] = []
    callee_saved: set[AArch64Register] = set()
    for block in lir.blocks:
        block.instructions = _expand_call_arguments(block.instructions, abi)
        assignment = assign_block_registers(
            block,
            register_file=AARCH64_REGISTER_FILE,
            use_callee_saved=is_native_function_has_frame(writer.config, function),
        )
        callee_saved.update(assignment.callee_saved)
        blocks.append(PlannedLIRBlock(block=block, assignment=assignment))

    return PlannedLIRFunction(blocks=blocks, callee_saved=callee_saved)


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
            planned_block,
            abi,
            function,
            saved_callee_registers=tuple(planned.callee_saved),
            dwarf=dwarf,
        )


def _expand_call_arguments(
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
    return expanded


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


def aarch64_emit_lir_block(  # noqa: PLR0913
    writer: AssemblyWriter,
    planned: PlannedLIRBlock,
    abi: AARCH64ABI,
    function: Function,
    *,
    saved_callee_registers: Sequence[AArch64Register] = (),
    dwarf: DWARF | None = None,
) -> None:
    block = planned.block
    for label in block.labels:
        writer.label(label)

    for ins in block.instructions:
        emit_lir_instr(
            writer,
            abi,
            ins,
            function,
            planned.assignment,
            saved_callee_registers=saved_callee_registers,
            dwarf=dwarf,
        )

    terminator = block.terminator
    if terminator is not None:
        emit_lir_instr(
            writer,
            abi,
            terminator,
            function,
            planned.assignment,
            saved_callee_registers=saved_callee_registers,
            dwarf=dwarf,
        )


SCRATCH_REGISTER = X16


def emit_lir_instr(  # noqa: PLR0913, PLR0917
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    ins: LIRInstr,
    owner_function: Function,
    alloc_register: RegisterAssignment,
    saved_callee_registers: Sequence[AArch64Register] = (),
    dwarf: DWARF | None = None,
) -> None:
    if isinstance(ins, SourceLocation):
        if dwarf is not None:
            dwarf.trace_source_location(ins.location)
        return

    writer.comment_eol(str(ins))

    match ins:
        # --- Arithmetic ---
        case Add(dst=d, a=a, b=b):
            _emit_arith(
                writer,
                "add",
                "fadd",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Sub(dst=d, a=a, b=b):
            _emit_arith(
                writer,
                "sub",
                "fsub",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Mul(dst=d, a=a, b=b):
            _emit_arith(
                writer,
                "mul",
                "fmul",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Div(dst=d, a=a, b=b):
            _emit_arith(
                writer,
                "sdiv",
                "fdiv",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Mod(dst=d, a=a, b=b):
            _emit_mod(writer, alloc_register(d), alloc_register(a), alloc_register(b))
        # --- Bitwise ---
        case And(dst=d, a=a, b=b):
            writer.instruction(
                "and",
                f"{alloc_register(d).view(64)}, {alloc_register(a).view(64)}, "
                f"{alloc_register(b).view(64)}",
            )
        case Or(dst=d, a=a, b=b):
            writer.instruction(
                "orr",
                f"{alloc_register(d).view(64)}, {alloc_register(a).view(64)}, "
                f"{alloc_register(b).view(64)}",
            )
        case Xor(dst=d, a=a, b=b):
            writer.instruction(
                "eor",
                f"{alloc_register(d).view(64)}, {alloc_register(a).view(64)}, "
                f"{alloc_register(b).view(64)}",
            )
        case Not(dst=d, a=a):
            writer.instruction(
                "mvn",
                f"{alloc_register(d).view(64)}, {alloc_register(a).view(64)}",
            )
        case Shl(dst=d, a=a, b=b):
            writer.instruction(
                "lsl",
                f"{alloc_register(d).view(64)}, {alloc_register(a).view(64)}, "
                f"{alloc_register(b).view(64)}",
            )
        case Shr(dst=d, a=a, b=b):
            writer.instruction(
                "lsr",
                f"{alloc_register(d).view(64)}, {alloc_register(a).view(64)}, "
                f"{alloc_register(b).view(64)}",
            )

        # --- Comparisons ---
        case Cmp(op=op, dst=d, a=a, b=b):
            _emit_cmp(
                writer,
                op,
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )

        # --- Memory ---
        case Load(dst=d, addr=addr, offset=offset, size=size):
            _emit_load(writer, alloc_register(d), alloc_register(addr), offset, size)
        case Store(addr=addr, val=val, offset=offset, size=size):
            _emit_store(writer, alloc_register(addr), alloc_register(val), offset, size)

        # --- Moves ---
        case MovImm(dst=d, imm=imm):
            _emit_mov_imm(writer, alloc_register(d), imm, d.cls, d.bits)
        case MovLabelAddr(dst=d, label=label):
            dst = alloc_register(d)
            writer.instruction("adrp", f"{dst}, {label}@PAGE")
            writer.instruction("add", f"{dst}, {dst}, {label}@PAGEOFF")
        case MovFrameAddr(dst=d, offset=offset):
            r = alloc_register(d).view(64)
            writer.instruction("mov", f"{r}, #{offset}")
            writer.instruction("sub", f"{r}, X29, {r}")

        # --- Control flow ---
        case Jmp(label=label):
            writer.instruction("b", label)
        case Jz(cond=c, label=label):
            writer.instruction("cbz", f"{alloc_register(c)}, {label}")
        case Jnz(cond=c, label=label):
            writer.instruction("cbnz", f"{alloc_register(c)}, {label}")
        case Call(
            target=target,
            args=args,
            dst=d,
            param_types=ptypes,
            return_type=rtype,
            stack_arguments=stack_arguments,
        ):
            _emit_call(
                writer,
                abi,
                name=target,
                args=list(args),
                param_types=ptypes,
                return_type=rtype,
                retval=d,
                alloc_register=alloc_register,
                stack_arguments=stack_arguments,
            )
        case CallIndirect(
            target=ptr,
            args=args,
            dst=d,
            param_types=ptypes,
            return_type=rtype,
            stack_arguments=stack_arguments,
        ):
            _emit_call_indirect(
                writer,
                abi,
                ptr=ptr,
                args=list(args),
                param_types=ptypes,
                return_type=rtype,
                retval=d,
                alloc_register=alloc_register,
                stack_arguments=stack_arguments,
            )
        case Ret(val=val):
            if val is not None:
                _load_return_value_from_vreg(
                    writer,
                    abi,
                    retval=val,
                    return_type=owner_function.return_type,
                    alloc_register=alloc_register,
                )
            if owner_function.return_type.size_in_bytes <= 0:
                # Keep the machine-level entry ABI stable: `_main` always
                # leaves an exit status in X0, even for `void main`.
                writer.instruction("mov", "X0, #0")
            if is_native_function_has_frame(writer.config, owner_function):
                restore_callee_frame(writer, saved_callee_registers)
            writer.instruction("ret", operands="")

        # --- Casts ---
        case CastIntToF32(dst=d, a=a):
            writer.instruction(
                "scvtf",
                f"{alloc_register(d).view(32)}, {alloc_register(a).view(32)}",
            )
        case CastIntToF64(dst=d, a=a):
            writer.instruction(
                "scvtf",
                f"{alloc_register(d).view(64)}, {alloc_register(a).view(64)}",
            )
        case CastF32ToInt(dst=d, a=a):
            writer.instruction(
                "fcvtzs",
                f"{alloc_register(d).view(64)}, {alloc_register(a).view(32)}",
            )
        case CastF64ToInt(dst=d, a=a):
            writer.instruction(
                "fcvtzs",
                f"{alloc_register(d).view(64)}, {alloc_register(a).view(64)}",
            )
        case CastF32ToF64(dst=d, a=a):
            writer.instruction(
                "fcvt",
                f"{alloc_register(d).view(64)}, {alloc_register(a).view(32)}",
            )
        case CastF64ToF32(dst=d, a=a):
            writer.instruction(
                "fcvt",
                f"{alloc_register(d).view(32)}, {alloc_register(a).view(64)}",
            )
        case CastExtend(dst=d, a=a, size=size, signed=signed):
            _emit_cast_extend(
                writer,
                alloc_register(d),
                alloc_register(a),
                size,
                signed=signed,
            )
        case CastTruncate(dst=d, a=a, size=size, signed=signed):
            _emit_cast_truncate(
                writer,
                alloc_register(d),
                alloc_register(a),
                size,
                signed=signed,
            )
        case CastNormalizeBool(dst=d, a=a):
            src = alloc_register(a).view(64)
            dst = alloc_register(d).view(64)
            writer.instruction("cmp", f"{src}, #0")
            writer.instruction("cset", f"{dst}, ne")

        # --- Misc ---
        case Syscall(dst=d, args=args, arg_count=argc):
            _emit_syscall(writer, abi, d, args, argc, alloc_register)
        case Breakpoint(code=code):
            assert 0 < code < 0xFFFF
            writer.instruction("brk", f"#{hex(code)}")
        case RawAsm(text=text):
            writer.raw_instruction(text)
        case Comment(text=text):
            writer.comment_eol(text)
        case Nop():
            pass
        case PushStack(src=src):
            writer.instruction("str", f"{alloc_register(src).view(64)}, [SP, #-16]!")
        case PopStack(dst=d):
            writer.instruction("ldr", f"{alloc_register(d).view(64)}, [SP], #16")
        case MoveToRegister(src=src, target=target, bits=bits):
            instr = "fmov" if target.cls is RegisterClass.FP else "mov"
            writer.instruction(
                instr,
                f"{target.view(bits)}, {alloc_register(src).view(bits)}",
            )
        case _:
            assert_never(ins)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _emit_arith(  # noqa: PLR0913, PLR0917
    writer: AssemblyWriter,
    gp_op: str,
    fp_op: str,
    dst: AArch64Register,
    a: AArch64Register,
    b: AArch64Register,
) -> None:
    if dst.cls == RegisterClass.FP:
        bits = dst.bits
        writer.instruction(fp_op, f"{dst}, {a.view(bits)}, {b.view(bits)}")
    else:
        writer.instruction(
            gp_op,
            f"{dst.view(64)}, {a.view(64)}, {b.view(64)}",
        )


def _emit_mod(
    writer: AssemblyWriter,
    dst: AArch64Register,
    a: AArch64Register,
    b: AArch64Register,
) -> None:
    tmp = SCRATCH_REGISTER
    writer.instruction("sdiv", f"{tmp}, {a.view(64)}, {b.view(64)}")
    writer.instruction("mul", f"{tmp}, {tmp}, {b.view(64)}")
    writer.instruction("sub", f"{dst.view(64)}, {a.view(64)}, {tmp}")


def _emit_cmp(
    writer: AssemblyWriter,
    op: CmpOp,
    dst: AArch64Register,
    a: AArch64Register,
    b: AArch64Register,
) -> None:
    cond = _CMP[op]
    if a.cls == RegisterClass.FP:
        bits = max(a.bits, b.bits)
        writer.instruction("fcmp", f"{a.view(bits)}, {b.view(bits)}")
    else:
        # Integer compares are always performed on full 64-bit registers:
        # 32-bit writes are zero-extended on AARCH64.
        writer.instruction("cmp", f"{a.view(64)}, {b.view(64)}")
    writer.instruction("cset", f"{dst}, {cond}")


def _emit_load(
    writer: AssemblyWriter,
    dst: AArch64Register,
    base: AArch64Register,
    offset: int,
    size: int,
) -> None:
    addr = f"[{base}" + (f", #{offset}" if offset else "") + "]"
    if dst.cls == RegisterClass.FP:
        d = dst.view(32 if size == 4 else 64)
        writer.instruction("ldr", f"{d}, {addr}")
        return
    d = dst.view(32 if size in (1, 2, 4) else 64)
    instr = {1: "ldrb", 2: "ldrh", 4: "ldr", 8: "ldr"}[size]
    writer.instruction(instr, f"{d}, {addr}")


def _emit_store(
    writer: AssemblyWriter,
    base: AArch64Register,
    val: AArch64Register,
    offset: int,
    size: int,
) -> None:
    addr = f"[{base}" + (f", #{offset}" if offset else "") + "]"
    if val.cls == RegisterClass.FP:
        v = val.view(32 if size == 4 else 64)
        writer.instruction("str", f"{v}, {addr}")
        return
    v = val.view(32 if size in (1, 2, 4) else 64)
    instr = {1: "strb", 2: "strh", 4: "str", 8: "str"}[size]
    writer.instruction(instr, f"{v}, {addr}")


def _emit_mov_imm(
    writer: AssemblyWriter,
    dst: AArch64Register,
    imm: int,
    cls: RegisterClass,
    bits: int,
) -> None:
    if cls == RegisterClass.FP:
        tmp = SCRATCH_REGISTER
        mov_imm_to_reg(writer, tmp, imm)
        writer.instruction("fmov", f"{dst}, {tmp.view(bits)}")
    elif cls == RegisterClass.GP:
        mov_imm_to_reg(writer, dst, imm)
    else:
        msg = f"unsupported class for MovImm: {cls}"
        raise InternalCompilerError(msg)


def _emit_cast_extend(
    writer: AssemblyWriter,
    dst: AArch64Register,
    src: AArch64Register,
    size: int,
    *,
    signed: bool,
) -> None:
    match (size, signed):
        case (1, True):
            writer.instruction("sxtb", f"{dst.view(64)}, {src.view(32)}")
        case (1, False):
            writer.instruction("uxtb", f"{dst.view(32)}, {src.view(32)}")
        case (2, True):
            writer.instruction("sxth", f"{dst.view(64)}, {src.view(32)}")
        case (2, False):
            writer.instruction("uxth", f"{dst.view(32)}, {src.view(32)}")
        case (4, True):
            writer.instruction("sxtw", f"{dst.view(64)}, {src.view(32)}")
        case (4, False):
            writer.instruction("mov", f"{dst.view(32)}, {src.view(32)}")
        case _:
            msg = f"unsupported cast extend size {size}/{signed}"
            raise InternalCompilerError(msg)


def _emit_cast_truncate(
    writer: AssemblyWriter,
    dst: AArch64Register,
    src: AArch64Register,
    size: int,
    *,
    signed: bool,
) -> None:
    # Truncation: just move the low bits; sign/zero-extension is a separate Extend.
    match size:
        case 1:
            writer.instruction("uxtb", f"{dst.view(32)}, {src.view(32)}")
        case 2:
            writer.instruction("uxth", f"{dst.view(32)}, {src.view(32)}")
        case 4:
            writer.instruction("mov", f"{dst.view(32)}, {src.view(32)}")
        case _:
            msg = f"unsupported cast truncate size {size}/{signed}"
            raise InternalCompilerError(msg)


def _emit_syscall(  # noqa: PLR0913, PLR0917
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


def _emit_call(  # noqa: PLR0913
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
    # Arguments are prepared before the call by `_expand_call_arguments`.
    assert not args
    assert not param_types

    writer.instruction("bl", name)

    if stack_arguments:
        drop_stack_slots(writer, slots_count=stack_arguments)

    if retval is not None and return_type is not None:
        _move_retval_to_vreg(writer, abi, retval, return_type, alloc_register)


def _emit_call_indirect(  # noqa: PLR0913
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
    # Arguments are prepared before the call by `_expand_call_arguments`.
    assert not args
    assert not param_types

    writer.instruction("blr", f"{alloc_register(ptr)}")

    if stack_arguments:
        drop_stack_slots(writer, slots_count=stack_arguments)

    if retval is not None and return_type is not None:
        _move_retval_to_vreg(writer, abi, retval, return_type, alloc_register)


def _move_retval_to_vreg(
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    retval: VirtualRegister,
    return_type: Type,
    alloc_register: RegisterAssignment,
) -> None:
    dst = alloc_register(retval)
    if return_type.is_fp:
        bits = 32 if return_type.size_in_bytes <= 4 else 64
        writer.instruction(
            "fmov",
            f"{dst.view(bits)}, {abi.retval_fp_register.view(bits)}",
        )
        return
    if return_type.size_in_bytes <= 4:
        writer.instruction(
            "mov",
            f"{dst.view(32)}, {abi.retval_primitive_register.view(32)}",
        )
        return
    if return_type.size_in_bytes <= 8:
        writer.instruction(
            "mov",
            f"{dst.view(64)}, {abi.retval_primitive_register.view(64)}",
        )
        return
    msg = f"Indirect return not implemented for {return_type}"
    raise InternalCompilerError(msg)


_CMP = {
    CmpOp.EQ: "eq",
    CmpOp.NE: "ne",
    CmpOp.LT: "lt",
    CmpOp.GT: "gt",
    CmpOp.LE: "le",
    CmpOp.GE: "ge",
}


def _load_return_value_from_vreg(
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    *,
    retval: VirtualRegister,
    return_type: Type,
    alloc_register: RegisterAssignment,
) -> None:
    sreg = alloc_register(retval).view(64)

    if return_type.is_fp:
        assert sreg.cls == RegisterClass.FP
        if isinstance(return_type, F32Type):
            treg = abi.retval_fp_register.view(32)
            writer.instruction("fmov", f"{treg}, {sreg.view(32)}")
        else:
            treg = abi.retval_fp_register.view(64)
            writer.instruction("fmov", f"{treg}, {sreg.view(64)}")
        return

    if return_type.size_in_bytes <= 0:
        return

    if return_type.size_in_bytes <= 4:
        treg = abi.retval_primitive_register.view(32)
        writer.instruction("mov", f"{treg}, {sreg.view(32)}")
        return

    if return_type.size_in_bytes <= 8:
        reg = abi.retval_primitive_register.view(64)
        writer.instruction("mov", f"{reg}, {sreg.view(64)}")
        return

    msg = f"Indirect return not implemented for {return_type}"
    raise InternalCompilerError(msg)
