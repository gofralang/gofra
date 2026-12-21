"""AArch64 integer width cast helpers."""

from libgofra.codegen.asm import AssemblyWriter
from libgofra.codegen.backends.aarch64.registers import AArch64Register
from libgofra.diagnostics import InternalCompilerError


def emit_int_to_f32(
    writer: AssemblyWriter,
    dst: AArch64Register,
    src: AArch64Register,
) -> None:
    writer.instruction("scvtf", f"{dst.view(32)}, {src.view(32)}")


def emit_int_to_f64(
    writer: AssemblyWriter,
    dst: AArch64Register,
    src: AArch64Register,
) -> None:
    writer.instruction("scvtf", f"{dst.view(64)}, {src.view(64)}")


def emit_f32_to_int(
    writer: AssemblyWriter,
    dst: AArch64Register,
    src: AArch64Register,
) -> None:
    writer.instruction("fcvtzs", f"{dst.view(64)}, {src.view(32)}")


def emit_f64_to_int(
    writer: AssemblyWriter,
    dst: AArch64Register,
    src: AArch64Register,
) -> None:
    writer.instruction("fcvtzs", f"{dst.view(64)}, {src.view(64)}")


def emit_f32_to_f64(
    writer: AssemblyWriter,
    dst: AArch64Register,
    src: AArch64Register,
) -> None:
    writer.instruction("fcvt", f"{dst.view(64)}, {src.view(32)}")


def emit_f64_to_f32(
    writer: AssemblyWriter,
    dst: AArch64Register,
    src: AArch64Register,
) -> None:
    writer.instruction("fcvt", f"{dst.view(32)}, {src.view(64)}")


def emit_normalize_bool(
    writer: AssemblyWriter,
    dst: AArch64Register,
    src: AArch64Register,
) -> None:
    writer.instruction("cmp", f"{src.view(64)}, #0")
    writer.instruction("cset", f"{dst.view(64)}, ne")


def emit_cast_extend(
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


def emit_cast_truncate(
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
