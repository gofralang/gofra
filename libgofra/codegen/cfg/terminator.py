from dataclasses import dataclass
from enum import Enum, auto

from libgofra.codegen.cfg.types import CFGOpIndex


class CFGTerminatorKind(Enum):
    """Kind of jump in the end of basic CFG block."""

    JMP = auto()  # Unconditional jump
    JNZ = auto()  # Jump if not zero
    JZ = auto()  # Jump if zero
    RET = auto()  # Return from a function
    FLT = auto()  # Fallthrough to next block


@dataclass(frozen=True, slots=True)
class CFGTerminator:
    kind: CFGTerminatorKind
    target: CFGOpIndex | None = None
    condition_op: CFGOpIndex | None = None
