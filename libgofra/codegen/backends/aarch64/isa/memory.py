"""AArch64 memory load/store instruction helpers."""

from libgofra.codegen.asm import AssemblyWriter
from libgofra.codegen.backends.aarch64.registers import AArch64Register
from libgofra.codegen.registers import RegisterClass


def emit_load(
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


def emit_store(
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
