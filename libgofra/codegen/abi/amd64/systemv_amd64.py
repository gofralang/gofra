from collections.abc import Sequence

from libgofra.codegen.backends.amd64.registers import (
    R8,
    R9,
    R10,
    RAX,
    RCX,
    RDI,
    RDX,
    RSI,
    XMM0,
    XMM1,
    XMM2,
    XMM3,
    XMM4,
    XMM5,
    XMM6,
    XMM7,
    AMD64Register,
)

from .amd64 import AMD64ABI


class SystemVAMD64ABI(AMD64ABI):
    arguments_64bit_registers: Sequence[AMD64Register] = [
        RDI,
        RSI,
        RDX,
        RCX,
        R8,
        R9,
    ]

    fp_arguments_registers: Sequence[AMD64Register] = [
        XMM0,
        XMM1,
        XMM2,
        XMM3,
        XMM4,
        XMM5,
        XMM6,
        XMM7,
    ]

    retval_fp_register: AMD64Register = XMM0

    syscall_arguments_registers: Sequence[AMD64Register] = [
        RDI,
        RSI,
        RDX,
        R10,
        R8,
        R9,
    ]

    syscall_number_register: AMD64Register = RAX
    retval_primitive_register: AMD64Register = RAX
    retval_composite_register: AMD64Register = RDX
    retval_indirect_pointer_register: AMD64Register = RDI  # noqa: vulture
