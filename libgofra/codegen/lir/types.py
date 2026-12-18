from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import TYPE_CHECKING

from libgofra.codegen.registers import VirtualRegister

if TYPE_CHECKING:
    from libgofra.types._base import Type


@dataclass(frozen=True, slots=True)
class Imm:
    """Integer immediate."""

    value: int

    def __str__(self) -> str:
        return str(self.value)


@dataclass(frozen=True, slots=True)
class Label:
    """Label reference (jump target)."""

    name: str

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True, slots=True)
class MemRef:
    """Memory operand: [base + offset]."""

    base: VirtualRegister
    offset: int = 0

    def __str__(self) -> str:
        if self.offset:
            return f"[{self.base} + {self.offset}]"
        return f"[{self.base}]"


type Operand = VirtualRegister | Imm | Label | MemRef


class LIROp(Enum):
    """Target-independent LIR operations."""

    POP = auto()

    # Arithmetic
    ADD = auto()
    SUB = auto()
    MUL = auto()
    DIV = auto()
    MOD = auto()
    NEG = auto()

    # Logical / bitwise
    AND = auto()
    OR = auto()
    XOR = auto()
    NOT = auto()
    SHL = auto()
    SHR = auto()

    # Comparisons (result is 0/1 in dst)  # noqa: ERA001
    CMP_EQ = auto()
    CMP_NE = auto()
    CMP_LT = auto()
    CMP_GT = auto()
    CMP_LE = auto()
    CMP_GE = auto()

    # Memory
    LOAD = auto()  # dst = *src
    STORE = auto()  # *dst = src

    # Moves / constants / addresses
    MOV_IMM = auto()  # dst = imm
    MOV_LABEL_ADDR = auto()  # dst = address of label
    MOV_FRAME_ADDR = auto()  # dst = frame_pointer - imm (local var address)

    # Control flow (terminators)
    JMP = auto()  # unconditional jump to label
    JZ = auto()  # jump if src == 0
    JNZ = auto()  # jump if src != 0
    CALL = auto()  # call label
    CALL_INDIRECT = auto()  # call src (VReg)
    RET = auto()  # return from function

    CAST_INT_TO_F32 = auto()
    CAST_INT_TO_F64 = auto()
    CAST_F32_TO_INT = auto()
    CAST_F64_TO_INT = auto()
    CAST_F32_TO_F64 = auto()
    CAST_F64_TO_F32 = auto()
    CAST_EXTEND = auto()  # size + signed in LIRInstr
    CAST_TRUNCATE = auto()  # size + signed in LIRInstr
    CAST_NORMALIZE_BOOL = auto()

    # Misc
    SYSCALL = auto()
    BREAKPOINT = auto()
    RAW_ASM = auto()
    COMMENT = auto()
    NOP = auto()


@dataclass(frozen=True, slots=True)
class LIRInstr:
    """One LIR instruction.

    Exactly one of `op` semantics: `dst`, `srcs`, `imm`, `label`, `size`,
    `arg_count`, `raw`, `comment` are used depending on `op`.
    """

    op: LIROp
    dst: VirtualRegister | None = None
    srcs: tuple[Operand, ...] = ()
    imm: int | None = None
    label: str | None = None
    # Memory access size in bytes (1/2/4/8) for LOAD/STORE
    size: int | None = None
    # Number of syscall arguments for SYSCALL
    arg_count: int | None = None
    # Raw asm text for RAW_ASM
    raw: str | None = None
    # Comment text for COMMENT
    comment: str | None = None
    signed: bool | None = None

    call_param_types: tuple[Type, ...] | None = None
    call_return_type: Type | None = None

    def __str__(self) -> str:
        parts: list[str] = [self.op.name]
        if self.dst is not None:
            parts.append(f"dst={self.dst}")
        if self.srcs:
            parts.append("srcs=" + ",".join(str(s) for s in self.srcs))
        if self.imm is not None:
            parts.append(f"imm={self.imm}")
        if self.label is not None:
            parts.append(f"label={self.label}")
        if self.size is not None:
            parts.append(f"size={self.size}")
        if self.arg_count is not None:
            parts.append(f"argc={self.arg_count}")
        if self.comment is not None:
            parts.append(f"# {self.comment}")
        return " ".join(parts)


@dataclass(slots=True)
class LIRFunction:
    """LIR function: blocks of LIRInstr with terminators and labels."""

    name: str
    # blocks are built by the CFG layer; this is just the content
    blocks: list[LIRBlock] = field(default_factory=list)
    # metadata for prologue/epilogue
    is_naked: bool = False
    is_public: bool = False
    return_type: Type | None = None


@dataclass(slots=True)
class LIRBlock:
    """One LIR basic block."""

    id: int
    instructions: list[LIRInstr] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)
    terminator: LIRInstr | None = None
    successors: list[int] = field(default_factory=list)
    predecessors: list[int] = field(default_factory=list)
    is_reachable: bool = True
