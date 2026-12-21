from collections.abc import Sequence

from libgofra.codegen.backends.aarch64.registers import (
    D0,
    D1,
    D2,
    D3,
    D4,
    D5,
    D6,
    D7,
    X0,
    X1,
    X2,
    X3,
    X4,
    X5,
    X6,
    X7,
    X8,
    X16,
    AArch64Register,
)

from .aarch64 import AARCH64ABI


class DarwinAARCH64ABI(AARCH64ABI):
    """ABI for Darwin (MacOS/iOS e.g) on AARCH64 (ARM64, M-series)."""

    arguments_64bit_registers: Sequence[AArch64Register] = [
        X0,
        X1,
        X2,
        X3,
        X4,
        X5,
        X6,
        X7,
    ]

    syscall_arguments_registers: Sequence[AArch64Register] = [X0, X1, X2, X3, X4, X5]

    fp_arguments_registers: Sequence[AArch64Register] = [D0, D1, D2, D3, D4, D5, D6, D7]

    retval_fp_register: AArch64Register = D0

    syscall_number_register: AArch64Register = X16
    retval_primitive_register: AArch64Register = X0
    retval_composite_register: AArch64Register = X1
    retval_indirect_pointer_register: AArch64Register = X8  # noqa: vulture
