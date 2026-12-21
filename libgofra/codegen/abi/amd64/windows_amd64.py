from collections.abc import Sequence

from libgofra.codegen.backends.amd64.registers import (
    R8,
    R9,
    RAX,
    RCX,
    RDX,
    XMM0,
    XMM1,
    XMM2,
    XMM3,
    AMD64Register,
)

from .amd64 import AMD64ABI


class WindowsAMD64ABI(AMD64ABI):
    """ABI for Windows on AMD64 (x86-64)."""

    arguments_64bit_registers: Sequence[AMD64Register] = (RCX, RDX, R8, R9)

    fp_arguments_registers: Sequence[AMD64Register] = (XMM0, XMM1, XMM2, XMM3)

    retval_fp_register: AMD64Register = XMM0

    syscall_arguments_registers: Sequence[AMD64Register] = (RCX, RDX, R8, R9)

    syscall_number_register: AMD64Register = RAX
    retval_primitive_register: AMD64Register = RAX
    retval_composite_register: AMD64Register = RDX
    retval_indirect_pointer_register: AMD64Register = RCX  # noqa: vulture
