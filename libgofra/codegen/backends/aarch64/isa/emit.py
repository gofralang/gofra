"""AArch64 LIR instruction emission dispatch."""

from collections.abc import Sequence
from typing import assert_never

from libgofra.codegen.abi import AARCH64ABI
from libgofra.codegen.asm import AssemblyWriter
from libgofra.codegen.backends.aarch64.isa.arithmetic import (
    emit_arith,
    emit_bitwise,
    emit_cmp,
    emit_logical_not,
    emit_mod,
    emit_shift,
)
from libgofra.codegen.backends.aarch64.isa.calls import (
    emit_call,
    emit_call_indirect,
    emit_syscall,
)
from libgofra.codegen.backends.aarch64.isa.casts import (
    emit_cast_extend,
    emit_cast_truncate,
    emit_f32_to_f64,
    emit_f32_to_int,
    emit_f64_to_f32,
    emit_f64_to_int,
    emit_int_to_f32,
    emit_int_to_f64,
    emit_normalize_bool,
)
from libgofra.codegen.backends.aarch64.isa.control import emit_ret
from libgofra.codegen.backends.aarch64.isa.memory import emit_load, emit_store
from libgofra.codegen.backends.aarch64.isa.moves import (
    emit_mov_frame_addr,
    emit_mov_imm,
    emit_mov_label_addr,
    emit_move_immediate_to_register,
    emit_move_to_register,
    emit_pop_stack,
    emit_push_stack,
)
from libgofra.codegen.backends.aarch64.registers import AArch64Register
from libgofra.codegen.dwarf.dwarf import DWARF
from libgofra.codegen.lir.register_allocator import RegisterAssignment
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
    Comment,
    Div,
    Jmp,
    Jnz,
    Jz,
    LIRBlock,
    LIRInstr,
    Load,
    Mod,
    MoveImmediateToRegister,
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
from libgofra.hir.function import Function


def aarch64_emit_lir_block(  # noqa: PLR0913
    writer: AssemblyWriter,
    block: LIRBlock,
    assignment: RegisterAssignment,
    abi: AARCH64ABI,
    function: Function,
    *,
    saved_callee_registers: Sequence[AArch64Register] = (),
    preserve_frame: bool = True,
    dwarf: DWARF | None = None,
) -> None:
    for label in block.labels:
        writer.label(label)

    for ins in block.instructions:
        emit_lir_instr(
            writer,
            abi,
            ins,
            function,
            assignment,
            saved_callee_registers=saved_callee_registers,
            preserve_frame=preserve_frame,
            dwarf=dwarf,
        )

    terminator = block.terminator
    if terminator is not None:
        emit_lir_instr(
            writer,
            abi,
            terminator,
            function,
            assignment,
            saved_callee_registers=saved_callee_registers,
            preserve_frame=preserve_frame,
            dwarf=dwarf,
        )


def emit_lir_instr(  # noqa: PLR0913
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    ins: LIRInstr,
    owner_function: Function,
    alloc_register: RegisterAssignment,
    *,
    saved_callee_registers: Sequence[AArch64Register] = (),
    preserve_frame: bool = True,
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
            emit_arith(
                writer,
                "add",
                "fadd",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Sub(dst=d, a=a, b=b):
            emit_arith(
                writer,
                "sub",
                "fsub",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Mul(dst=d, a=a, b=b):
            emit_arith(
                writer,
                "mul",
                "fmul",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Div(dst=d, a=a, b=b):
            emit_arith(
                writer,
                "sdiv",
                "fdiv",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Mod(dst=d, a=a, b=b):
            emit_mod(writer, alloc_register(d), alloc_register(a), alloc_register(b))
        # --- Bitwise ---
        case And(dst=d, a=a, b=b):
            emit_bitwise(
                writer,
                "and",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Or(dst=d, a=a, b=b):
            emit_bitwise(
                writer,
                "orr",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Xor(dst=d, a=a, b=b):
            emit_bitwise(
                writer,
                "eor",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Not(dst=d, a=a):
            emit_logical_not(writer, alloc_register(d), alloc_register(a))
        case Shl(dst=d, a=a, b=b):
            emit_shift(
                writer,
                "lsl",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )
        case Shr(dst=d, a=a, b=b):
            emit_shift(
                writer,
                "lsr",
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )

        # --- Comparisons ---
        case Cmp(op=op, dst=d, a=a, b=b):
            emit_cmp(
                writer,
                op,
                alloc_register(d),
                alloc_register(a),
                alloc_register(b),
            )

        # --- Memory ---
        case Load(dst=d, addr=addr, offset=offset, size=size):
            emit_load(writer, alloc_register(d), alloc_register(addr), offset, size)
        case Store(addr=addr, val=val, offset=offset, size=size):
            emit_store(writer, alloc_register(addr), alloc_register(val), offset, size)

        # --- Moves ---
        case MovImm(dst=d, imm=imm):
            emit_mov_imm(writer, alloc_register(d), imm, d.cls, d.bits)
        case MovLabelAddr(dst=d, label=label):
            emit_mov_label_addr(writer, alloc_register(d), label)
        case MovFrameAddr(dst=d, offset=offset):
            emit_mov_frame_addr(writer, alloc_register(d), offset)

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
            emit_call(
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
            emit_call_indirect(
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
            emit_ret(
                writer,
                abi,
                owner_function,
                alloc_register,
                saved_callee_registers,
                val,
                preserve_frame=preserve_frame,
            )

        # --- Casts ---
        case CastIntToF32(dst=d, a=a):
            emit_int_to_f32(writer, alloc_register(d), alloc_register(a))
        case CastIntToF64(dst=d, a=a):
            emit_int_to_f64(writer, alloc_register(d), alloc_register(a))
        case CastF32ToInt(dst=d, a=a):
            emit_f32_to_int(writer, alloc_register(d), alloc_register(a))
        case CastF64ToInt(dst=d, a=a):
            emit_f64_to_int(writer, alloc_register(d), alloc_register(a))
        case CastF32ToF64(dst=d, a=a):
            emit_f32_to_f64(writer, alloc_register(d), alloc_register(a))
        case CastF64ToF32(dst=d, a=a):
            emit_f64_to_f32(writer, alloc_register(d), alloc_register(a))
        case CastExtend(dst=d, a=a, size=size, signed=signed):
            emit_cast_extend(
                writer,
                alloc_register(d),
                alloc_register(a),
                size,
                signed=signed,
            )
        case CastTruncate(dst=d, a=a, size=size, signed=signed):
            emit_cast_truncate(
                writer,
                alloc_register(d),
                alloc_register(a),
                size,
                signed=signed,
            )
        case CastNormalizeBool(dst=d, a=a):
            emit_normalize_bool(writer, alloc_register(d), alloc_register(a))

        # --- Misc ---
        case Syscall(dst=d, args=args, arg_count=argc):
            emit_syscall(writer, abi, d, args, argc, alloc_register)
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
            emit_push_stack(writer, alloc_register(src))
        case PopStack(dst=d):
            emit_pop_stack(writer, alloc_register(d))
        case MoveToRegister(src=src, target=target, bits=bits):
            emit_move_to_register(writer, alloc_register(src), target, bits)
        case MoveImmediateToRegister(target=target, imm=imm, bits=bits):
            emit_move_immediate_to_register(writer, target, imm, bits)
        case _:
            assert_never(ins)
