"""AArch64 control-flow and function return helpers."""

from collections.abc import Sequence

from libgofra.codegen.abi import AARCH64ABI
from libgofra.codegen.asm import AssemblyWriter
from libgofra.codegen.backends.aarch64.frame import restore_callee_frame
from libgofra.codegen.backends.aarch64.isa.moves import is_same_register
from libgofra.codegen.backends.aarch64.registers import AArch64Register
from libgofra.codegen.lir.register_allocator import RegisterAssignment
from libgofra.codegen.registers import RegisterClass, VirtualRegister
from libgofra.diagnostics import InternalCompilerError
from libgofra.hir.function import Function
from libgofra.types import Type
from libgofra.types.primitive.floats import F32Type


def emit_ret(  # noqa: PLR0913, PLR0917
    writer: AssemblyWriter,
    abi: AARCH64ABI,
    owner_function: Function,
    alloc_register: RegisterAssignment,
    saved_callee_registers: Sequence[AArch64Register],
    val: VirtualRegister | None,
    *,
    preserve_frame: bool,
) -> None:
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
    if preserve_frame:
        restore_callee_frame(writer, saved_callee_registers)
    writer.instruction("ret", operands="")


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
        else:
            treg = abi.retval_fp_register.view(64)
        if is_same_register(treg, sreg):
            return
        writer.instruction("fmov", f"{treg}, {sreg.view(treg.bits)}")
        return

    if return_type.size_in_bytes <= 0:
        return

    if return_type.size_in_bytes <= 4:
        treg = abi.retval_primitive_register.view(32)
        if is_same_register(treg, sreg):
            return
        writer.instruction("mov", f"{treg}, {sreg.view(32)}")
        return

    if return_type.size_in_bytes <= 8:
        reg = abi.retval_primitive_register.view(64)
        if is_same_register(reg, sreg):
            return
        writer.instruction("mov", f"{reg}, {sreg.view(64)}")
        return

    msg = f"Indirect return not implemented for {return_type}"
    raise InternalCompilerError(msg)
