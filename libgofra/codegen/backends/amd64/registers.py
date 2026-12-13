"""Consts and types related to AMD64 registers and architecture (including FFI/ABI/IPC)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from libgofra.codegen.registers import Register, RegisterClass

_GP = ["rax", "rcx", "rdx", "rbx", "rsp", "rbp", "rsi", "rdi"]
_GP32 = ["eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi"]


@dataclass(frozen=True, slots=True)
class AMD64Register(Register):
    def _validate(self) -> None: ...
    def __str__(self) -> str:
        match self.cls:
            case RegisterClass.GP | RegisterClass.SP:
                if self.index < 8:
                    return (_GP if self.bits == 64 else _GP32)[self.index]
                return f"r{self.index}" if self.bits == 64 else f"r{self.index}d"
            case RegisterClass.FP:
                return f"xmm{self.index}"
            case _:
                raise ValueError


####
# Bare AMD64 related
####


# Registers specification for AMD64
# Skips some of registers due to currently being unused
type AMD64_GP_REGISTERS = Literal[
    "rax",
    "eax",
    "rbx",
    "rdi",
    "edx",
    "rsi",
    "rcx",
    "rdx",
    "r10",
    "r8",
    "r9",
]

type AMD64_FP_REGISTERS = Literal[
    "xmm0",
    "xmm1",
    "xmm2",
    "xmm3",
    "xmm4",
    "xmm5",
    "xmm6",
    "xmm7",
]

type AMD64_REGISTERS = AMD64_GP_REGISTERS | AMD64_FP_REGISTERS


####
# Linux related
####

# Epilogue
AMD64_LINUX_EPILOGUE_EXIT_CODE = 0
AMD64_LINUX_EPILOGUE_EXIT_SYSCALL_NUMBER = 60


GP, FP = RegisterClass.GP, RegisterClass.FP
RAX = AMD64Register(GP, 0, 64)
RCX = AMD64Register(GP, 1, 64)
RDX = AMD64Register(GP, 2, 64)
RBX = AMD64Register(GP, 3, 64)
RSP = AMD64Register(GP, 4, 64)
RBP = AMD64Register(GP, 5, 64)
RSI = AMD64Register(GP, 6, 64)
RDI = AMD64Register(GP, 7, 64)
R8, R9, R10, R11, R12, R13, R14, R15 = (AMD64Register(GP, i, 64) for i in range(8, 16))
XMM0, XMM1, XMM2, XMM3, XMM4, XMM5, XMM6, XMM7 = (
    AMD64Register(FP, i, 64) for i in range(8)
)
