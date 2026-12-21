from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import TYPE_CHECKING

from libgofra.codegen.registers import Register, VirtualRegister

if TYPE_CHECKING:
    from libgofra.lexer.tokens import TokenLocation
    from libgofra.types._base import Type


# ---------------------------------------------------------------------------
# Operands
# ---------------------------------------------------------------------------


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


# ---------------------------------------------------------------------------
# Structured LIR instructions
# ---------------------------------------------------------------------------

# --- Arithmetic ---


@dataclass(frozen=True, slots=True)
class Add:
    dst: VirtualRegister
    a: VirtualRegister
    b: VirtualRegister

    def __str__(self) -> str:
        return f"ADD dst={self.dst} srcs={self.a},{self.b}"


@dataclass(frozen=True, slots=True)
class Sub:
    dst: VirtualRegister
    a: VirtualRegister
    b: VirtualRegister

    def __str__(self) -> str:
        return f"SUB dst={self.dst} srcs={self.a},{self.b}"


@dataclass(frozen=True, slots=True)
class Mul:
    dst: VirtualRegister
    a: VirtualRegister
    b: VirtualRegister

    def __str__(self) -> str:
        return f"MUL dst={self.dst} srcs={self.a},{self.b}"


@dataclass(frozen=True, slots=True)
class Div:
    dst: VirtualRegister
    a: VirtualRegister
    b: VirtualRegister

    def __str__(self) -> str:
        return f"DIV dst={self.dst} srcs={self.a},{self.b}"


@dataclass(frozen=True, slots=True)
class Mod:
    dst: VirtualRegister
    a: VirtualRegister
    b: VirtualRegister

    def __str__(self) -> str:
        return f"MOD dst={self.dst} srcs={self.a},{self.b}"


@dataclass(frozen=True, slots=True)
class Neg:
    dst: VirtualRegister
    a: VirtualRegister

    def __str__(self) -> str:
        return f"NEG dst={self.dst} srcs={self.a}"


# --- Logical / bitwise ---


@dataclass(frozen=True, slots=True)
class And:
    dst: VirtualRegister
    a: VirtualRegister
    b: VirtualRegister

    def __str__(self) -> str:
        return f"AND dst={self.dst} srcs={self.a},{self.b}"


@dataclass(frozen=True, slots=True)
class Or:
    dst: VirtualRegister
    a: VirtualRegister
    b: VirtualRegister

    def __str__(self) -> str:
        return f"OR dst={self.dst} srcs={self.a},{self.b}"


@dataclass(frozen=True, slots=True)
class Xor:
    dst: VirtualRegister
    a: VirtualRegister
    b: VirtualRegister

    def __str__(self) -> str:
        return f"XOR dst={self.dst} srcs={self.a},{self.b}"


@dataclass(frozen=True, slots=True)
class Not:
    dst: VirtualRegister
    a: VirtualRegister

    def __str__(self) -> str:
        return f"NOT dst={self.dst} srcs={self.a}"


@dataclass(frozen=True, slots=True)
class Shl:
    dst: VirtualRegister
    a: VirtualRegister
    b: VirtualRegister

    def __str__(self) -> str:
        return f"SHL dst={self.dst} srcs={self.a},{self.b}"


@dataclass(frozen=True, slots=True)
class Shr:
    dst: VirtualRegister
    a: VirtualRegister
    b: VirtualRegister

    def __str__(self) -> str:
        return f"SHR dst={self.dst} srcs={self.a},{self.b}"


# --- Comparisons ---


class CmpOp(Enum):
    EQ = auto()
    NE = auto()
    LT = auto()
    GT = auto()
    LE = auto()
    GE = auto()


@dataclass(frozen=True, slots=True)
class Cmp:
    op: CmpOp
    dst: VirtualRegister
    a: VirtualRegister
    b: VirtualRegister

    def __str__(self) -> str:
        return f"CMP_{self.op.name} dst={self.dst} srcs={self.a},{self.b}"


# --- Memory ---


@dataclass(frozen=True, slots=True)
class Load:
    dst: VirtualRegister
    addr: VirtualRegister
    offset: int = 0
    size: int = 8

    def __str__(self) -> str:
        if self.offset:
            return (
                f"LOAD dst={self.dst} addr={self.addr}+{self.offset} size={self.size}"
            )
        return f"LOAD dst={self.dst} addr={self.addr} size={self.size}"


@dataclass(frozen=True, slots=True)
class Store:
    addr: VirtualRegister
    val: VirtualRegister
    offset: int = 0
    size: int = 8

    def __str__(self) -> str:
        if self.offset:
            return (
                f"STORE addr={self.addr}+{self.offset} val={self.val} size={self.size}"
            )
        return f"STORE addr={self.addr} val={self.val} size={self.size}"


# --- Moves / constants / addresses ---


@dataclass(frozen=True, slots=True)
class MovImm:
    dst: VirtualRegister
    imm: int

    def __str__(self) -> str:
        return f"MOV_IMM dst={self.dst} imm={self.imm}"


@dataclass(frozen=True, slots=True)
class MovLabelAddr:
    dst: VirtualRegister
    label: str

    def __str__(self) -> str:
        return f"MOV_LABEL_ADDR dst={self.dst} label={self.label}"


@dataclass(frozen=True, slots=True)
class MovFrameAddr:
    dst: VirtualRegister
    offset: int

    def __str__(self) -> str:
        return f"MOV_FRAME_ADDR dst={self.dst} offset={self.offset}"


# --- Control flow (terminators / jumps) ---


@dataclass(frozen=True, slots=True)
class Jmp:
    label: str

    def __str__(self) -> str:
        return f"JMP label={self.label}"


@dataclass(frozen=True, slots=True)
class Jz:
    cond: VirtualRegister
    label: str

    def __str__(self) -> str:
        return f"JZ cond={self.cond} label={self.label}"


@dataclass(frozen=True, slots=True)
class Jnz:
    cond: VirtualRegister
    label: str

    def __str__(self) -> str:
        return f"JNZ cond={self.cond} label={self.label}"


@dataclass(frozen=True, slots=True)
class Call:
    target: str
    args: tuple[VirtualRegister, ...]
    dst: VirtualRegister | None
    param_types: tuple[Type, ...]
    return_type: Type | None
    stack_arguments: int = 0

    def __str__(self) -> str:
        return (
            f"CALL {self.target} args={self.args} dst={self.dst} "
            f"params={self.param_types} ret={self.return_type} "
            f"stack_args={self.stack_arguments}"
        )


@dataclass(frozen=True, slots=True)
class CallIndirect:
    target: VirtualRegister
    args: tuple[VirtualRegister, ...]
    dst: VirtualRegister | None
    param_types: tuple[Type, ...]
    return_type: Type | None
    stack_arguments: int = 0

    def __str__(self) -> str:
        return (
            f"CALL_INDIRECT {self.target} args={self.args} dst={self.dst} "
            f"params={self.param_types} ret={self.return_type} "
            f"stack_args={self.stack_arguments}"
        )


@dataclass(frozen=True, slots=True)
class Ret:
    val: VirtualRegister | None = None

    def __str__(self) -> str:
        return f"RET val={self.val}"


# --- Casts ---


@dataclass(frozen=True, slots=True)
class CastIntToF32:
    dst: VirtualRegister
    a: VirtualRegister

    def __str__(self) -> str:
        return f"CAST_INT_TO_F32 dst={self.dst} src={self.a}"


@dataclass(frozen=True, slots=True)
class CastIntToF64:
    dst: VirtualRegister
    a: VirtualRegister

    def __str__(self) -> str:
        return f"CAST_INT_TO_F64 dst={self.dst} src={self.a}"


@dataclass(frozen=True, slots=True)
class CastF32ToInt:
    dst: VirtualRegister
    a: VirtualRegister

    def __str__(self) -> str:
        return f"CAST_F32_TO_INT dst={self.dst} src={self.a}"


@dataclass(frozen=True, slots=True)
class CastF64ToInt:
    dst: VirtualRegister
    a: VirtualRegister

    def __str__(self) -> str:
        return f"CAST_F64_TO_INT dst={self.dst} src={self.a}"


@dataclass(frozen=True, slots=True)
class CastF32ToF64:
    dst: VirtualRegister
    a: VirtualRegister

    def __str__(self) -> str:
        return f"CAST_F32_TO_F64 dst={self.dst} src={self.a}"


@dataclass(frozen=True, slots=True)
class CastF64ToF32:
    dst: VirtualRegister
    a: VirtualRegister

    def __str__(self) -> str:
        return f"CAST_F64_TO_F32 dst={self.dst} src={self.a}"


@dataclass(frozen=True, slots=True)
class CastExtend:
    dst: VirtualRegister
    a: VirtualRegister
    size: int  # source size in bytes (1/2/4)
    signed: bool

    def __str__(self) -> str:
        return f"CAST_EXTEND dst={self.dst} src={self.a} size={self.size} signed={self.signed}"


@dataclass(frozen=True, slots=True)
class CastTruncate:
    dst: VirtualRegister
    a: VirtualRegister
    size: int  # target size in bytes (1/2/4)
    signed: bool

    def __str__(self) -> str:
        return f"CAST_TRUNCATE dst={self.dst} src={self.a} size={self.size} signed={self.signed}"


@dataclass(frozen=True, slots=True)
class CastNormalizeBool:
    dst: VirtualRegister
    a: VirtualRegister

    def __str__(self) -> str:
        return f"CAST_NORMALIZE_BOOL dst={self.dst} src={self.a}"


# --- Misc ---


@dataclass(frozen=True, slots=True)
class Syscall:
    dst: VirtualRegister | None
    args: tuple[VirtualRegister, ...]
    arg_count: int

    def __str__(self) -> str:
        return f"SYSCALL argc={self.arg_count} args={self.args} dst={self.dst}"


@dataclass(frozen=True, slots=True)
class Breakpoint:
    code: int

    def __str__(self) -> str:
        return f"BREAKPOINT code={self.code}"


@dataclass(frozen=True, slots=True)
class RawAsm:
    text: str

    def __str__(self) -> str:
        return f"RAW_ASM {self.text!r}"


@dataclass(frozen=True, slots=True)
class Comment:
    text: str

    def __str__(self) -> str:
        return f"COMMENT {self.text!r}"


@dataclass(frozen=True, slots=True)
class SourceLocation:
    """Marks that following instructions originate from this source location."""

    location: TokenLocation

    def __str__(self) -> str:
        return f"LOC {self.location!r}"


@dataclass(frozen=True, slots=True)
class Nop:
    def __str__(self) -> str:
        return "NOP"


@dataclass(frozen=True, slots=True)
class PushStack:
    src: VirtualRegister

    def __str__(self) -> str:
        return f"PUSH_STACK src={self.src}"


@dataclass(frozen=True, slots=True)
class PopStack:
    dst: VirtualRegister

    def __str__(self) -> str:
        return f"POP_STACK dst={self.dst}"


@dataclass(frozen=True, slots=True)
class MoveToRegister:
    """Move a virtual register into a fixed physical register (e.g ABI argument)."""

    src: VirtualRegister
    target: Register
    bits: int = 64

    def __str__(self) -> str:
        return f"MOV_REG {self.target} <- {self.src} ({self.bits} bits)"


# ---------------------------------------------------------------------------
# Union
# ---------------------------------------------------------------------------

type LIRInstr = (
    Add
    | Sub
    | Mul
    | Div
    | Mod
    | Neg
    | And
    | Or
    | Xor
    | Not
    | Shl
    | Shr
    | Cmp
    | Load
    | Store
    | MovImm
    | MovLabelAddr
    | MovFrameAddr
    | Jmp
    | Jz
    | Jnz
    | Call
    | CallIndirect
    | Ret
    | CastIntToF32
    | CastIntToF64
    | CastF32ToInt
    | CastF64ToInt
    | CastF32ToF64
    | CastF64ToF32
    | CastExtend
    | CastTruncate
    | CastNormalizeBool
    | Syscall
    | Breakpoint
    | RawAsm
    | Comment
    | SourceLocation
    | PushStack
    | PopStack
    | MoveToRegister
    | Nop
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def instr_dst(ins: LIRInstr) -> VirtualRegister | None:
    """Return the destination vreg, or None if the instruction has no dst."""
    match ins:
        case (
            Add(dst=d)
            | Sub(dst=d)
            | Mul(dst=d)
            | Div(dst=d)
            | Mod(dst=d)
            | Neg(dst=d)
            | And(dst=d)
            | Or(dst=d)
            | Xor(dst=d)
            | Not(dst=d)
            | Shl(dst=d)
            | Shr(dst=d)
            | Cmp(dst=d)
            | Load(dst=d)
            | MovImm(dst=d)
            | MovLabelAddr(dst=d)
            | MovFrameAddr(dst=d)
            | CastIntToF32(dst=d)
            | CastIntToF64(dst=d)
            | CastF32ToInt(dst=d)
            | CastF64ToInt(dst=d)
            | CastF32ToF64(dst=d)
            | CastF64ToF32(dst=d)
            | CastExtend(dst=d)
            | CastTruncate(dst=d)
            | CastNormalizeBool(dst=d)
        ):
            return d
        case Call(dst=d) | CallIndirect(dst=d) | Syscall(dst=d):
            return d
        case PopStack(dst=d):
            return d
        case (
            Store()
            | Jmp()
            | Jz()
            | Jnz()
            | Ret()
            | Breakpoint()
            | RawAsm()
            | Comment()
            | SourceLocation()
            | PushStack()
            | MoveToRegister()
            | Nop()
        ):
            return None
    return None


def instr_uses(ins: LIRInstr) -> tuple[VirtualRegister, ...]:
    """Return all vregs used as sources by the instruction."""
    match ins:
        case (
            Add(a=a, b=b)
            | Sub(a=a, b=b)
            | Mul(a=a, b=b)
            | Div(a=a, b=b)
            | Mod(a=a, b=b)
            | And(a=a, b=b)
            | Or(a=a, b=b)
            | Xor(a=a, b=b)
            | Shl(a=a, b=b)
            | Shr(a=a, b=b)
            | Cmp(a=a, b=b)
        ):
            return (a, b)
        case (
            Neg(a=a)
            | Not(a=a)
            | CastIntToF32(a=a)
            | CastIntToF64(a=a)
            | CastF32ToInt(a=a)
            | CastF64ToInt(a=a)
            | CastF32ToF64(a=a)
            | CastF64ToF32(a=a)
            | CastExtend(a=a)
            | CastTruncate(a=a)
            | CastNormalizeBool(a=a)
        ):
            return (a,)
        case Load(addr=addr):
            return (addr,)
        case Store(addr=addr, val=val):
            return (addr, val)
        case MovImm():
            return ()
        case MovLabelAddr():
            return ()
        case MovFrameAddr():
            return ()
        case Jmp():
            return ()
        case Jz(cond=cond) | Jnz(cond=cond):
            return (cond,)
        case Call(args=args):
            return args
        case CallIndirect(target=t, args=args):
            return (t, *args)
        case Ret(val=val):
            return (val,) if val is not None else ()
        case Syscall(args=args):
            return args
        case PushStack(src=src) | MoveToRegister(src=src):
            return (src,)
        case PopStack():
            return ()
        case Breakpoint() | RawAsm() | Comment() | SourceLocation() | Nop():
            return ()
    return ()


# ---------------------------------------------------------------------------
# Blocks / functions
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class LIRFunction:
    """LIR function: blocks of LIRInstr with terminators and labels."""

    name: str
    blocks: list[LIRBlock] = field(default_factory=list)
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
