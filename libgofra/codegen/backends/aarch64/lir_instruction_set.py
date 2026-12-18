from typing import assert_never

from libgofra.codegen.abi import AARCH64ABI
from libgofra.codegen.backends.aarch64.abi_call_convention import (
    aarch64_abi_argument_target_registers,
)
from libgofra.codegen.backends.aarch64.frame import (
    restore_callee_frame,
)
from libgofra.codegen.backends.aarch64.primitive_instructions import mov_imm_to_reg
from libgofra.codegen.backends.aarch64.register_allocator import (
    RegisterAssignment,
    assign_block_registers,
)
from libgofra.codegen.backends.aarch64.registers import (
    X0,
    X16,
)
from libgofra.codegen.backends.aarch64.writer import WriterProtocol
from libgofra.codegen.common.string_pool import StringPool
from libgofra.codegen.config import CodegenConfig
from libgofra.codegen.lir.lowering import lower_hir_to_lir
from libgofra.codegen.lir.types import LIRBlock, LIRInstr, LIROp, MemRef, Operand
from libgofra.codegen.registers import RegisterClass, VirtualRegister
from libgofra.diagnostics import InternalCompilerError
from libgofra.hir.function import Function
from libgofra.hir.module import Module
from libgofra.types import Type
from libgofra.types.primitive.floats import F32Type


def aarch64_function_instruction_set_via_lir(  # noqa: PLR0913, PLR0917
    writer: WriterProtocol,
    abi: AARCH64ABI,
    string_pool: StringPool,
    program: Module,
    function: Function,
    config: CodegenConfig,
) -> None:
    """Write executable instructions from given operators."""
    lir = lower_hir_to_lir(
        function=function,
        module=program,
        string_pool=string_pool,
        config=config,
    )

    writer.comment_eol(
        f"{function.name} = {function.parameters} -> {function.return_type}",
    )

    for block in lir.blocks:
        aarch64_emit_lir_block(writer, block, abi, function)


def aarch64_emit_lir_block(
    writer: WriterProtocol,
    block: LIRBlock,
    abi: AARCH64ABI,
    function: Function,
) -> None:
    reg_assignment = assign_block_registers(block)
    for label in block.labels:
        writer.label(label)

    for ins in block.instructions:
        emit_lir_instr(writer, abi, ins, function, reg_assignment)

    terminator = block.terminator
    if terminator is not None:
        emit_lir_instr(writer, abi, terminator, function, reg_assignment)


SCRATCH_REGISTER = X16


def emit_lir_instr(
    writer: WriterProtocol,
    abi: AARCH64ABI,
    ins: LIRInstr,
    owner_function: Function,
    alloc_register: RegisterAssignment,
) -> None:
    op = ins.op
    writer.comment(str(ins))
    match op:
        case LIROp.MOV_IMM:
            assert ins.dst is not None
            assert ins.imm is not None
            assert ins.dst.cls in (RegisterClass.GP, RegisterClass.FP)

            dst = alloc_register(ins.dst)
            if ins.dst.cls == RegisterClass.FP:
                tmp = SCRATCH_REGISTER
                mov_imm_to_reg(writer, tmp, ins.imm)
                writer.instruction(f"fmov {dst}, {tmp.view(dst.bits)}")
            elif ins.dst.cls == RegisterClass.GP:
                mov_imm_to_reg(writer, dst, ins.imm)

        case LIROp.RET:
            if ins.srcs:
                assert len(ins.srcs) == 1
                retval = ins.srcs[0]
                assert isinstance(retval, VirtualRegister)
                _load_return_value_from_vreg(
                    writer,
                    abi,
                    retval=retval,
                    return_type=owner_function.return_type,
                    alloc_register=alloc_register,
                )
            restore_callee_frame(writer)
            writer.instruction("ret")

        case LIROp.CAST_NORMALIZE_BOOL:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 1
            assert isinstance(ins.srcs[0], VirtualRegister)

            src = alloc_register(ins.srcs[0])
            dst = alloc_register(ins.dst)

            writer.instruction(f"cmp {src}, #0")
            writer.instruction(f"cset {dst}, ne")

        case LIROp.NOP:
            pass

        case LIROp.JMP:
            assert ins.label is not None
            writer.instruction(f"b {ins.label}")
            return

        case LIROp.CAST_INT_TO_F32 | LIROp.CAST_INT_TO_F64:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 1
            assert isinstance(ins.srcs[0], VirtualRegister)
            src = alloc_register(ins.srcs[0])
            dst = alloc_register(ins.dst)

            bits = 64 if ins.op == LIROp.CAST_INT_TO_F64 else 32
            writer.instruction(f"scvtf {dst.view(bits)}, {src.view(bits)}")
        case LIROp.CAST_F32_TO_INT:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 1
            assert isinstance(ins.srcs[0], VirtualRegister)
            src = alloc_register(ins.srcs[0])
            dst = alloc_register(ins.dst)

            writer.instruction(f"fcvtzs {dst.view(64)}, {src.view(32)}")
        case LIROp.CAST_F64_TO_INT:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 1
            assert isinstance(ins.srcs[0], VirtualRegister)
            src = alloc_register(ins.srcs[0])
            dst = alloc_register(ins.dst)

            writer.instruction(f"fcvtzs {dst.view(64)}, {src.view(64)}")
        case LIROp.MOV_FRAME_ADDR:
            assert ins.dst is not None
            assert ins.imm is not None
            r = alloc_register(ins.dst)
            writer.instruction(f"mov {r}, #{ins.imm}")
            writer.instruction(f"sub {r}, X29, {r}")

        case LIROp.CAST_F32_TO_F64:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 1
            assert isinstance(ins.srcs[0], VirtualRegister)
            src = alloc_register(ins.srcs[0])
            dst = alloc_register(ins.dst)

            writer.instruction(f"fcvt {dst.view(64)}, {src.view(32)}")
        case LIROp.CAST_F64_TO_F32:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 1
            assert isinstance(ins.srcs[0], VirtualRegister)
            src = alloc_register(ins.srcs[0])
            dst = alloc_register(ins.dst)

            writer.instruction(f"fcvt {dst.view(32)}, {src.view(64)}")
        case LIROp.CAST_EXTEND | LIROp.CAST_TRUNCATE:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 1
            assert isinstance(ins.srcs[0], VirtualRegister)
            src = alloc_register(ins.srcs[0])
            dst = alloc_register(ins.dst)

            assert ins.size is not None
            assert ins.signed is not None
            match (ins.size, ins.signed):
                case (1, True):
                    writer.instruction(f"sxtb {dst.view(64)}, {src.view(32)}")
                case (1, False):
                    writer.instruction(f"uxtb {dst.view(32)}, {src.view(32)}")
                case (2, True):
                    writer.instruction(f"sxth {dst.view(64)}, {src.view(32)}")
                case (2, False):
                    writer.instruction(f"uxth {dst.view(32)}, {src.view(32)}")
                case (4, True):
                    writer.instruction(f"sxtw {dst.view(64)}, {src.view(32)}")
                case (4, False):
                    writer.instruction(f"mov {dst.view(32)}, {src.view(32)}")
                case _:
                    msg = f"unsupported cast size {ins.size}/{ins.signed}"
                    raise InternalCompilerError(msg)

        case (
            LIROp.CMP_EQ
            | LIROp.CMP_NE
            | LIROp.CMP_LT
            | LIROp.CMP_GT
            | LIROp.CMP_LE
            | LIROp.CMP_GE
        ):
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 2
            assert isinstance(ins.srcs[0], VirtualRegister)
            assert isinstance(ins.srcs[1], VirtualRegister)

            a = alloc_register(ins.srcs[0])
            b = alloc_register(ins.srcs[1])
            dst = alloc_register(ins.dst)

            cond = _CMP[op]
            if a.cls == RegisterClass.FP:
                bits = a.bits
                writer.instruction(f"fcmp {a}, {b}")
                writer.instruction(f"cset {dst}, {cond}")
            else:
                writer.instruction(f"cmp {a}, {b}")
                writer.instruction(f"cset {dst}, {cond}")
        case LIROp.JZ | LIROp.JNZ:
            assert len(ins.srcs) == 1
            assert ins.label is not None
            cond = ins.srcs[0]
            assert isinstance(cond, VirtualRegister)
            instr = "cbz" if op == LIROp.JZ else "cbnz"

            cond = alloc_register(cond)
            writer.instruction(f"{instr} {cond}, {ins.label}")
        case LIROp.MOV_LABEL_ADDR:
            assert ins.dst is not None
            assert ins.label is not None
            dst = alloc_register(ins.dst)
            writer.instruction(f"adrp {dst}, {ins.label}@PAGE")
            writer.instruction(f"add {dst}, {dst}, {ins.label}@PAGEOFF")
        case LIROp.LOAD:
            assert ins.dst is not None
            assert len(ins.srcs) == 1
            mem = ins.srcs[0]
            assert isinstance(mem, MemRef)
            assert ins.size
            size = ins.size
            base_reg = alloc_register(mem.base)
            if ins.dst.cls == RegisterClass.FP:
                dst = alloc_register(ins.dst).view(32 if size == 4 else 64)
                writer.instruction(f"ldr {dst}, [{base_reg}]")
            else:
                dst = alloc_register(ins.dst).view(32 if size in (1, 2, 4) else 64)
                instr = {1: "ldrb", 2: "ldrh", 4: "ldr", 8: "ldr"}[size]
                writer.instruction(f"{instr} {dst}, [{base_reg}]")
        case LIROp.STORE:
            assert len(ins.srcs) == 2
            mem, val = ins.srcs[0], ins.srcs[1]
            assert isinstance(mem, MemRef)
            assert isinstance(val, VirtualRegister)
            size = ins.size or 8
            base_reg = alloc_register(mem.base)

            if val.cls == RegisterClass.FP:
                val_reg = alloc_register(val).view(32 if size == 4 else 64)
                writer.instruction(f"str {val_reg}, [{base_reg}]")
            else:
                val_reg = alloc_register(val).view(32 if size in (1, 2, 4) else 64)
                instr = {1: "strb", 2: "strh", 4: "str", 8: "str"}[size]
                writer.instruction(f"{instr} {val_reg}, [{base_reg}]")
        case LIROp.ADD | LIROp.SUB | LIROp.MUL | LIROp.DIV:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 2
            assert isinstance(ins.srcs[0], VirtualRegister)
            assert isinstance(ins.srcs[1], VirtualRegister)

            a = alloc_register(ins.srcs[0])
            b = alloc_register(ins.srcs[1])
            dst = alloc_register(ins.dst)

            if dst.cls == RegisterClass.FP:
                bits = dst.bits
                op_name = {
                    LIROp.ADD: "fadd",
                    LIROp.SUB: "fsub",
                    LIROp.MUL: "fmul",
                    LIROp.DIV: "fdiv",
                }[op]
                writer.instruction(f"{op_name} {dst}, {a.view(bits)}, {b.view(bits)}")
            else:
                op_name = {
                    LIROp.ADD: "add",
                    LIROp.SUB: "sub",
                    LIROp.MUL: "mul",
                    LIROp.DIV: "sdiv",
                }[op]
                writer.instruction(f"{op_name} {dst}, {a}, {b}")
        case LIROp.MOD:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 2
            assert isinstance(ins.srcs[0], VirtualRegister)
            assert isinstance(ins.srcs[1], VirtualRegister)

            a = alloc_register(ins.srcs[0])
            b = alloc_register(ins.srcs[1])
            dst = alloc_register(ins.dst)

            tmp = SCRATCH_REGISTER
            writer.instruction(f"sdiv {tmp}, {a}, {b}")
            writer.instruction(f"mul {tmp}, {tmp}, {b}")
            writer.instruction(f"sub {dst}, {a}, {tmp}")
        case LIROp.NEG:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 1
            assert isinstance(ins.srcs[0], VirtualRegister)

            a = alloc_register(ins.srcs[0])
            dst = alloc_register(ins.dst)
            writer.instruction(f"neg {dst}, {a}")
        case LIROp.NOT:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 1
            assert isinstance(ins.srcs[0], VirtualRegister)

            a = alloc_register(ins.srcs[0])
            dst = alloc_register(ins.dst)
            writer.instruction(f"mvn {dst}, {a}")
        case LIROp.AND:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 2
            assert isinstance(ins.srcs[0], VirtualRegister)
            assert isinstance(ins.srcs[1], VirtualRegister)

            a = alloc_register(ins.srcs[0])
            b = alloc_register(ins.srcs[1])
            dst = alloc_register(ins.dst)
            writer.instruction(f"and {dst}, {a}, {b}")
        case LIROp.OR:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 2
            assert isinstance(ins.srcs[0], VirtualRegister)
            assert isinstance(ins.srcs[1], VirtualRegister)

            a = alloc_register(ins.srcs[0])
            b = alloc_register(ins.srcs[1])
            dst = alloc_register(ins.dst)
            writer.instruction(f"orr {dst}, {a}, {b}")
        case LIROp.XOR:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 2
            assert isinstance(ins.srcs[0], VirtualRegister)
            assert isinstance(ins.srcs[1], VirtualRegister)

            a = alloc_register(ins.srcs[0])
            b = alloc_register(ins.srcs[1])
            dst = alloc_register(ins.dst)
            writer.instruction(f"eor {dst}, {a}, {b}")
        case LIROp.SHL:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 2
            assert isinstance(ins.srcs[0], VirtualRegister)
            assert isinstance(ins.srcs[1], VirtualRegister)

            a = alloc_register(ins.srcs[0])
            b = alloc_register(ins.srcs[1])
            dst = alloc_register(ins.dst)
            writer.instruction(f"lsl {dst}, {a}, {b}")
        case LIROp.SHR:
            assert isinstance(ins.dst, VirtualRegister)
            assert len(ins.srcs) == 2
            assert isinstance(ins.srcs[0], VirtualRegister)
            assert isinstance(ins.srcs[1], VirtualRegister)

            a = alloc_register(ins.srcs[0])
            b = alloc_register(ins.srcs[1])
            dst = alloc_register(ins.dst)
            writer.instruction(f"lsr {dst}, {a}, {b}")
        case LIROp.SYSCALL:
            assert ins.arg_count is not None
            assert len(ins.srcs) == ins.arg_count + 1, (
                f"SYSCALL expects {ins.arg_count + 1} srcs (number + args), got {len(ins.srcs)}"
            )
            number = ins.srcs[0]
            args = ins.srcs[1:]
            assert isinstance(number, VirtualRegister)
            num_reg = str(abi.syscall_number_register)
            writer.instruction(f"mov {num_reg}, {alloc_register(number)}")
            for arg, target in zip(args, abi.syscall_arguments_registers, strict=False):
                assert isinstance(arg, VirtualRegister)
                writer.instruction(f"mov {target}, {alloc_register(arg)}")
            writer.instruction("svc #0x80")
            writer.instruction(f"cneg {X0}, {X0}, cs")
            if ins.dst is not None:
                writer.instruction(f"mov {alloc_register(ins.dst)}, {X0}")

        case LIROp.BREAKPOINT:
            code = ins.imm
            assert code
            assert 0 < code < 0xFFFF
            writer.instruction(f"brk #{hex(code)}")
            return
        case LIROp.RAW_ASM:
            assert ins.raw is not None
            writer.instruction(ins.raw)
        case LIROp.COMMENT:
            if ins.comment:
                writer.comment_eol(ins.comment)
        case LIROp.POP:
            assert ins.dst is not None
            dst = alloc_register(ins.dst)
            writer.instruction(f"ldr {dst}, [SP], #16")
        case LIROp.CALL:
            assert ins.label is not None
            assert ins.call_param_types is not None
            _emit_call(
                writer,
                abi,
                name=ins.label,
                args=list(ins.srcs),
                param_types=ins.call_param_types,
                return_type=ins.call_return_type,
                retval=ins.dst,
                alloc_register=alloc_register,
            )
        case LIROp.CALL_INDIRECT:
            assert len(ins.srcs) >= 1
            assert ins.call_param_types is not None
            ptr = ins.srcs[0]
            args = list(ins.srcs[1:])
            assert isinstance(ptr, VirtualRegister)
            _emit_call_indirect(
                writer,
                abi,
                ptr=ptr,
                args=args,
                param_types=ins.call_param_types,
                return_type=ins.call_return_type,
                retval=ins.dst,
                alloc_register=alloc_register,
            )
        case _:
            assert_never(op)


def _emit_call_indirect(  # noqa: PLR0913
    writer: WriterProtocol,
    abi: AARCH64ABI,
    *,
    ptr: VirtualRegister,
    args: list[Operand],
    param_types: tuple[Type, ...],
    return_type: Type | None,
    retval: VirtualRegister | None,
    alloc_register: RegisterAssignment,
) -> None:

    targets = aarch64_abi_argument_target_registers(abi, list(param_types))
    for arg, target, ptype in zip(args, targets, param_types, strict=True):
        if target is None:
            msg = "Stack-passed arguments not implemented"
            raise InternalCompilerError(msg)
        assert isinstance(arg, VirtualRegister)
        bits = 32 if ptype.size_in_bytes <= 4 else 64
        instr = "fmov" if ptype.is_fp else "mov"

        treg = alloc_register(target)
        argreg = alloc_register(arg)
        writer.instruction(f"{instr} {treg.view(bits)}, {argreg.view(bits)}")

    ptrreg = alloc_register(ptr)
    writer.instruction(f"blr {ptrreg}")
    if retval is not None and return_type is not None:
        retval_reg = alloc_register(retval)
        if return_type.is_fp:
            bits = 32 if return_type.size_in_bytes <= 4 else 64
            writer.instruction(
                f"fmov {retval_reg.view(bits)}, {abi.retval_fp_register.view(bits)}",
            )
        elif return_type.size_in_bytes <= 4:
            writer.instruction(
                f"mov {retval_reg.view(32)}, {abi.retval_primitive_register.view(32)}",
            )
        elif return_type.size_in_bytes <= 8:
            writer.instruction(
                f"mov {retval_reg.view(64)}, {abi.retval_primitive_register.view(64)}",
            )
        else:
            msg = f"indirect return not implemented for {return_type}"
            raise InternalCompilerError(msg)


def _emit_call(  # noqa: PLR0913
    writer: WriterProtocol,
    abi: AARCH64ABI,
    *,
    name: str,
    args: list[Operand],
    param_types: tuple[Type, ...],
    return_type: Type | None,
    retval: VirtualRegister | None,
    alloc_register: RegisterAssignment,
) -> None:

    targets = aarch64_abi_argument_target_registers(abi, list(param_types))
    assert len(args) == len(param_types) == len(targets), (
        f"ABI arg mismatch: {len(args)} args, {len(param_types)} types, "
        f"{len(targets)} targets"
    )
    for arg, target, ptype in zip(args, targets, param_types, strict=False):
        if target is None:
            msg = "Stack-passed arguments not implemented"
            raise InternalCompilerError(msg)
        assert isinstance(arg, VirtualRegister)
        bits = 32 if ptype.size_in_bytes <= 4 else 64
        if ptype.is_fp:
            writer.instruction(
                f"fmov {target.view(bits)}, {alloc_register(arg).view(bits)}",
            )
        else:
            writer.instruction(
                f"mov {target.view(bits)}, {alloc_register(arg).view(bits)}",
            )

    writer.instruction(f"bl {name}")

    if retval is not None and return_type is not None:
        if return_type.is_fp:
            if isinstance(return_type, F32Type):
                sreg = abi.retval_fp_register.view(32)
                writer.instruction(f"fmov {alloc_register(retval).view(32)}, {sreg}")
            else:
                writer.instruction(
                    f"fmov {alloc_register(retval).view(64)}, {abi.retval_fp_register}",
                )
        elif return_type.size_in_bytes <= 4:
            reg = abi.retval_primitive_register.view(32)
            writer.instruction(f"mov {alloc_register(retval).view(32)}, {reg}")
        elif return_type.size_in_bytes <= 8:
            reg = abi.retval_primitive_register.view(64)
            writer.instruction(f"mov {alloc_register(retval).view(64)}, {reg}")
        else:
            msg = f"Indirect return not implemented for {return_type}"
            raise InternalCompilerError(msg)


_CMP = {
    LIROp.CMP_EQ: "eq",
    LIROp.CMP_NE: "ne",
    LIROp.CMP_LT: "lt",
    LIROp.CMP_GT: "gt",
    LIROp.CMP_LE: "le",
    LIROp.CMP_GE: "ge",
}


def _load_return_value_from_vreg(
    writer: WriterProtocol,
    abi: AARCH64ABI,
    *,
    retval: VirtualRegister,
    return_type: Type,
    alloc_register: RegisterAssignment,
) -> None:

    sreg = alloc_register(retval).view(64)

    if return_type.is_fp:
        treg = abi.retval_fp_register.view(32)
        assert sreg.cls == RegisterClass.FP
        if isinstance(return_type, F32Type):
            writer.instruction(f"fmov {treg.view(32)}, {sreg.view(32)}")
        else:
            writer.instruction(f"fmov {treg.view(64)}, {sreg.view(64)}")
        return

    if return_type.size_in_bytes <= 0:
        return

    if return_type.size_in_bytes <= 4:
        treg = abi.retval_primitive_register.view(32)
        writer.instruction(f"mov {treg}, {sreg.view(32)}")
        return

    if return_type.size_in_bytes <= 8:
        reg = abi.retval_primitive_register.view(64)
        writer.instruction(f"mov {reg}, {sreg.view(64)}")
        return

    msg = f"Indirect return not implemented for {return_type}"
    raise InternalCompilerError(msg)
