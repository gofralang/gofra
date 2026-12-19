from __future__ import annotations

from typing import TYPE_CHECKING

from libgofra.codegen.registers import RegisterClass, VirtualRegister

from .types import (
    Add,
    And,
    Breakpoint,
    Call,
    CallIndirect,
    CastExtend,
    CastF32ToF64,
    CastF32ToInt,
    CastF64ToF32,
    CastF64ToInt,
    CastIntToF32,
    CastIntToF64,
    CastNormalizeBool,
    CastTruncate,
    Cmp,
    CmpOp,
    Comment,
    Div,
    Jmp,
    Jnz,
    Jz,
    Label,
    LIRInstr,
    Load,
    Mod,
    MovFrameAddr,
    MovImm,
    MovLabelAddr,
    Mul,
    Neg,
    Nop,
    Not,
    Or,
    PopStack,
    RawAsm,
    Ret,
    Shl,
    Shr,
    Store,
    Sub,
    Syscall,
    Xor,
)

if TYPE_CHECKING:
    from libgofra.types import Type


VReg = VirtualRegister


class LIRBuilder:
    """Builder for LIR instructions within a function.

    Tracks VReg allocation (id counter) and label counter.
    Does not know about HIR/CFG — just emits LIRInstr.
    """

    def __init__(self) -> None:
        self._next_vreg_id = 0
        self._next_label_id = 0
        self._instrs: list[LIRInstr] = []

    # --- VReg / Label allocation ---

    def vreg(
        self,
        cls: RegisterClass = RegisterClass.GP,
        bits: int = 64,
    ) -> VirtualRegister:
        v = VirtualRegister(index=self._next_vreg_id, cls=cls, bits=bits)
        self._next_vreg_id += 1
        return v

    def label(self, prefix: str = "L") -> Label:
        name = f".L_{prefix}_{self._next_label_id}"
        self._next_label_id += 1
        return Label(name)

    # --- Raw emit ---

    def emit(self, instr: LIRInstr) -> None:
        self._instrs.append(instr)

    def take_instrs(self) -> list[LIRInstr]:
        instrs = self._instrs
        self._instrs = []
        return instrs

    @property
    def instrs(self) -> list[LIRInstr]:
        return self._instrs

    # --- Arithmetic ---

    def add(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Add(dst=dst, a=a, b=b))

    def sub(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Sub(dst=dst, a=a, b=b))

    def mul(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Mul(dst=dst, a=a, b=b))

    def div(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Div(dst=dst, a=a, b=b))

    def mod(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Mod(dst=dst, a=a, b=b))

    def neg(self, dst: VReg, a: VReg) -> None:
        self.emit(Neg(dst=dst, a=a))

    # --- Logical / bitwise ---
    #
    def pop(self, dst: VReg, size: int = 8) -> None:
        self.emit(PopStack(dst=dst, size=size))

    def and_(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(And(dst=dst, a=a, b=b))

    def or_(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Or(dst=dst, a=a, b=b))

    def xor(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Xor(dst=dst, a=a, b=b))

    def not_(self, dst: VReg, a: VReg) -> None:
        self.emit(Not(dst=dst, a=a))

    def shl(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Shl(dst=dst, a=a, b=b))

    def shr(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Shr(dst=dst, a=a, b=b))

    # --- Comparisons ---

    def cmp_eq(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Cmp(op=CmpOp.EQ, dst=dst, a=a, b=b))

    def cmp_ne(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Cmp(op=CmpOp.NE, dst=dst, a=a, b=b))

    def cmp_lt(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Cmp(op=CmpOp.LT, dst=dst, a=a, b=b))

    def cmp_gt(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Cmp(op=CmpOp.GT, dst=dst, a=a, b=b))

    def cmp_le(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Cmp(op=CmpOp.LE, dst=dst, a=a, b=b))

    def cmp_ge(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(Cmp(op=CmpOp.GE, dst=dst, a=a, b=b))

    # --- Memory ---

    def load(self, dst: VReg, addr: VReg, offset: int = 0, size: int = 8) -> None:
        self.emit(Load(dst=dst, addr=addr, offset=offset, size=size))

    def store(self, addr: VReg, value: VReg, offset: int = 0, size: int = 8) -> None:
        self.emit(Store(addr=addr, val=value, offset=offset, size=size))

    # --- Moves / constants / addresses ---

    def mov_imm(self, dst: VirtualRegister, imm: int) -> None:
        self.emit(MovImm(dst=dst, imm=imm))

    def mov_label_addr(self, dst: VReg, label: str) -> None:
        self.emit(MovLabelAddr(dst=dst, label=label))

    def mov_frame_addr(self, dst: VReg, offset: int) -> None:
        self.emit(MovFrameAddr(dst=dst, offset=offset))

    # --- Casts ---

    def cast_int_to_f32(self, dst: VReg, src: VReg) -> None:
        self.emit(CastIntToF32(dst=dst, a=src))

    def cast_int_to_f64(self, dst: VReg, src: VReg) -> None:
        self.emit(CastIntToF64(dst=dst, a=src))

    def cast_f32_to_int(self, dst: VReg, src: VReg) -> None:
        self.emit(CastF32ToInt(dst=dst, a=src))

    def cast_f64_to_int(self, dst: VReg, src: VReg) -> None:
        self.emit(CastF64ToInt(dst=dst, a=src))

    def cast_f32_to_f64(self, dst: VReg, src: VReg) -> None:
        self.emit(CastF32ToF64(dst=dst, a=src))

    def cast_f64_to_f32(self, dst: VReg, src: VReg) -> None:
        self.emit(CastF64ToF32(dst=dst, a=src))

    def cast_extend(self, dst: VReg, src: VReg, *, size: int, signed: bool) -> None:
        self.emit(CastExtend(dst=dst, a=src, size=size, signed=signed))

    def cast_truncate(self, dst: VReg, src: VReg, *, size: int, signed: bool) -> None:
        self.emit(CastTruncate(dst=dst, a=src, size=size, signed=signed))

    def cast_normalize_bool(self, dst: VReg, src: VReg) -> None:
        self.emit(CastNormalizeBool(dst=dst, a=src))

    # --- Control flow ---

    def jmp(self, label: str) -> None:
        self.emit(Jmp(label=label))

    def jz(self, cond: VReg, label: str) -> None:
        self.emit(Jz(cond=cond, label=label))

    def jnz(self, cond: VReg, label: str) -> None:
        self.emit(Jnz(cond=cond, label=label))

    def call(
        self,
        label: str,
        *,
        args: list[VReg] | None = None,
        dst: VReg | None = None,
        param_types: tuple[Type, ...] = (),
        return_type: Type | None = None,
    ) -> None:
        self.emit(
            Call(
                target=label,
                args=tuple(args or ()),
                dst=dst,
                param_types=param_types,
                return_type=return_type,
            ),
        )

    def call_indirect(
        self,
        ptr: VReg,
        *,
        args: list[VReg] | None = None,
        dst: VReg | None = None,
        param_types: tuple[Type, ...] = (),
        return_type: Type | None = None,
    ) -> None:
        self.emit(
            CallIndirect(
                target=ptr,
                args=tuple(args or ()),
                dst=dst,
                param_types=param_types,
                return_type=return_type,
            ),
        )

    def ret(self, retval: VReg | None) -> None:
        self.emit(Ret(val=retval))

    # --- Misc ---

    def syscall(
        self,
        *,
        number: VReg,
        args: list[VReg],
        dst: VReg,
        arg_count: int,
    ) -> None:
        self.emit(
            Syscall(
                dst=dst,
                args=(number, *args),
                arg_count=arg_count,
            ),
        )

    def breakpoint(self, imm: int = 0xDEAD) -> None:
        self.emit(Breakpoint(code=imm))

    def raw_asm(self, text: str) -> None:
        self.emit(RawAsm(text=text))

    def comment(self, text: str) -> None:
        self.emit(Comment(text=text))

    def nop(self) -> None:
        self.emit(Nop())
