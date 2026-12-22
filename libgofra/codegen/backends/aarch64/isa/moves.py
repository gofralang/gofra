"""AArch64 move, address materialization and operand stack helpers."""

from libgofra.codegen.asm import AssemblyWriter
from libgofra.codegen.backends.aarch64.primitive_instructions import mov_imm_to_reg
from libgofra.codegen.backends.aarch64.registers import X16, AArch64Register
from libgofra.codegen.registers import Register, RegisterClass
from libgofra.diagnostics import InternalCompilerError


def emit_mov_imm(
    writer: AssemblyWriter,
    dst: AArch64Register,
    imm: int,
    cls: RegisterClass,
    bits: int,
) -> None:
    if cls == RegisterClass.FP:
        mov_imm_to_reg(writer, X16, imm)
        writer.instruction("fmov", f"{dst}, {X16.view(bits)}")
    elif cls == RegisterClass.GP:
        mov_imm_to_reg(writer, dst, imm)
    else:
        msg = f"unsupported class for MovImm: {cls}"
        raise InternalCompilerError(msg)


def emit_move_immediate_to_register(
    writer: AssemblyWriter,
    target: Register,
    imm: int,
    bits: int,
) -> None:
    if target.cls is RegisterClass.FP:
        mov_imm_to_reg(writer, X16, imm)
        writer.instruction("fmov", f"{target.view(bits)}, {X16.view(bits)}")
        return
    mov_imm_to_reg(writer, AArch64Register(target.cls, target.index, bits), imm)


def emit_mov_label_addr(
    writer: AssemblyWriter,
    dst: AArch64Register,
    label: str,
) -> None:
    writer.instruction("adrp", f"{dst}, {label}@PAGE")
    writer.instruction("add", f"{dst}, {dst}, {label}@PAGEOFF")


def emit_mov_frame_addr(
    writer: AssemblyWriter,
    dst: AArch64Register,
    offset: int,
) -> None:
    r = dst.view(64)
    writer.instruction("mov", f"{r}, #{offset}")
    writer.instruction("sub", f"{r}, X29, {r}")


def is_same_register(a: Register, b: Register) -> bool:
    return a.index == b.index and a.cls == b.cls


def emit_push_stack(writer: AssemblyWriter, src: AArch64Register) -> None:
    writer.instruction("str", f"{src.view(64)}, [SP, #-16]!")


def emit_pop_stack(writer: AssemblyWriter, dst: AArch64Register) -> None:
    writer.instruction("ldr", f"{dst.view(64)}, [SP], #16")


def emit_move_to_register(
    writer: AssemblyWriter,
    src: AArch64Register,
    target: Register,
    bits: int,
) -> None:
    instr = "fmov" if target.cls is RegisterClass.FP else "mov"
    writer.instruction(
        instr,
        f"{target.view(bits)}, {src.view(bits)}",
    )
