"""Consts and types related to AARCH64 registers and architecture (including FFI/ABI/IPC)."""

from __future__ import annotations

from dataclasses import dataclass

from libgofra.codegen.registers import Register, RegisterClass

_PREFIX = {
    (RegisterClass.GP, 64): "X",
    (RegisterClass.GP, 32): "W",
    (RegisterClass.FP, 128): "Q",
    (RegisterClass.FP, 64): "D",
    (RegisterClass.FP, 32): "S",
}


@dataclass(frozen=True, slots=True)
class AArch64Register(Register):
    def __str__(self) -> str:
        match self.cls:
            case RegisterClass.SP:
                return "SP" if self.bits == 64 else "WSP"
            case RegisterClass.ZERO:
                return "XZR" if self.bits == 64 else "WZR"
            case _:
                return f"{_PREFIX[(self.cls, self.bits)]}{self.index}"


# Caller-saved registers available for arbitrary temporaries
GP_CALLER_SAVED_POOL = (9, 10, 11, 12, 13, 14, 15)
FP_CALLER_SAVED_POOL = tuple(range(16, 32))

# Callee-saved registers, preserved by the function prologue/epilogue.
# Values live across a call must be allocated here.
GP_CALLEE_SAVED_POOL = tuple(range(19, 29))
FP_CALLEE_SAVED_POOL = tuple(range(8, 16))

####
# Bare AARCH64 related
####

# Stack is alignment to specified bytes count
# Each cell of an stack must be within that size
# Pushing >2 cells onto stack will lead to cell overflow due to language stack nature.
AARCH64_STACK_ALIGNMENT = 16
AARCH64_STACK_ALIGNMENT_BIN = 4  # 2 ** 4 -> AARCH64_STACK_ALIGNMENT

# Bits count (size) for different word types
AARCH64_HALF_WORD_BITS = 0xFFFF  # 4 bytes (16 bits)
AARCH64_DOUBLE_WORD_BITS = 0xFFFF_FFFF_FFFF_FFFF  # 16 bytes (64 bits)

# fmt: off
(
    X0, X1, X2, X3, X4, X5, X6, X7, X8, X9,  # noqa: vulture
    X10, X11, X12, X13, X14, X15, X16, X17,  # noqa: vulture
    X18, X19, X20, X21, X22, X23, X24, X25,  # noqa: vulture
    X26, X27, X28, X29, X30,                 # noqa: vulture
) = (AArch64Register(RegisterClass.GP, i, 64) for i in range(31))
(
    W0, W1, W2, W3, W4, W5, W6, W7, W8, W9,  # noqa: vulture
    W10, W11, W12, W13, W14, W15, W16, W17,  # noqa: vulture
    W18, W19, W20, W21, W22, W23, W24, W25,  # noqa: vulture
    W26, W27, W28, W29, W30,                 # noqa: vulture
) = (AArch64Register(RegisterClass.GP, i, 32) for i in range(31))

(
    D0, D1, D2, D3, D4, D5, D6, D7, D8, D9,   # noqa: vulture
    D10, D11, D12, D13, D14, D15, D16, D17,   # noqa: vulture
    D18, D19, D20, D21, D22, D23, D24, D25,   # noqa: vulture
    D26, D27, D28, D29, D30, D31,             # noqa: vulture
) = (AArch64Register(RegisterClass.FP, i, 64) for i in range(32))
# fmt: on

STACK_POINTER = AArch64Register(RegisterClass.SP, 31, 64)

XZR = AArch64Register(RegisterClass.ZERO, 31, 64)
SP = STACK_POINTER
