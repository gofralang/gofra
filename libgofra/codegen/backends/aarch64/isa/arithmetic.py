"""AArch64 arithmetic, bitwise and comparison instruction helpers."""

from libgofra.codegen.asm import AssemblyWriter
from libgofra.codegen.backends.aarch64.registers import X16, AArch64Register
from libgofra.codegen.lir.types import CmpOp
from libgofra.codegen.registers import RegisterClass


def emit_arith(  # noqa: PLR0913, PLR0917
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


def emit_bitwise(
    writer: AssemblyWriter,
    opcode: str,
    dst: AArch64Register,
    a: AArch64Register,
    b: AArch64Register,
) -> None:
    writer.instruction(
        opcode,
        f"{dst.view(64)}, {a.view(64)}, {b.view(64)}",
    )


def emit_logical_not(
    writer: AssemblyWriter,
    dst: AArch64Register,
    a: AArch64Register,
) -> None:
    # Booleans are 0/1, so logical not is xor with 1 (bitwise not would yield 0/-1).
    writer.instruction("eor", f"{dst.view(64)}, {a.view(64)}, #1")


def emit_shift(
    writer: AssemblyWriter,
    opcode: str,
    dst: AArch64Register,
    a: AArch64Register,
    b: AArch64Register,
) -> None:
    writer.instruction(
        opcode,
        f"{dst.view(64)}, {a.view(64)}, {b.view(64)}",
    )


def emit_mod(
    writer: AssemblyWriter,
    dst: AArch64Register,
    a: AArch64Register,
    b: AArch64Register,
) -> None:
    writer.instruction("sdiv", f"{X16}, {a.view(64)}, {b.view(64)}")
    writer.instruction("mul", f"{X16}, {X16}, {b.view(64)}")
    writer.instruction("sub", f"{dst.view(64)}, {a.view(64)}, {X16}")


def emit_cmp(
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


_CMP = {
    CmpOp.EQ: "eq",
    CmpOp.NE: "ne",
    CmpOp.LT: "lt",
    CmpOp.GT: "gt",
    CmpOp.LE: "le",
    CmpOp.GE: "ge",
}
