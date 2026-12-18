from __future__ import annotations

from typing import TYPE_CHECKING

from libgofra.codegen.registers import RegisterClass, VirtualRegister

from .types import (
    Label,
    LIRInstr,
    LIROp,
    MemRef,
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

    def pop(self, dst: VReg) -> None:
        self.emit(LIRInstr(LIROp.POP, dst=dst))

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
        self.emit(LIRInstr(LIROp.ADD, dst=dst, srcs=(a, b)))

    def sub(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.SUB, dst=dst, srcs=(a, b)))

    def mul(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.MUL, dst=dst, srcs=(a, b)))

    def div(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.DIV, dst=dst, srcs=(a, b)))

    def mod(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.MOD, dst=dst, srcs=(a, b)))

    def neg(self, dst: VReg, a: VReg) -> None:
        self.emit(LIRInstr(LIROp.NEG, dst=dst, srcs=(a,)))

    # --- Logical / bitwise ---

    def and_(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.AND, dst=dst, srcs=(a, b)))

    def or_(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.OR, dst=dst, srcs=(a, b)))

    def xor(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.XOR, dst=dst, srcs=(a, b)))

    def not_(self, dst: VReg, a: VReg) -> None:
        self.emit(LIRInstr(LIROp.NOT, dst=dst, srcs=(a,)))

    def shl(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.SHL, dst=dst, srcs=(a, b)))

    def shr(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.SHR, dst=dst, srcs=(a, b)))

    # --- Comparisons ---

    def cmp_eq(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.CMP_EQ, dst=dst, srcs=(a, b)))

    def cmp_ne(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.CMP_NE, dst=dst, srcs=(a, b)))

    def cmp_lt(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.CMP_LT, dst=dst, srcs=(a, b)))

    def cmp_gt(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.CMP_GT, dst=dst, srcs=(a, b)))

    def cmp_le(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.CMP_LE, dst=dst, srcs=(a, b)))

    def cmp_ge(self, dst: VReg, a: VReg, b: VReg) -> None:
        self.emit(LIRInstr(LIROp.CMP_GE, dst=dst, srcs=(a, b)))

    # --- Memory ---

    def load(self, dst: VReg, addr: VReg, offset: int = 0, size: int = 8) -> None:
        self.emit(
            LIRInstr(LIROp.LOAD, dst=dst, srcs=(MemRef(addr, offset),), size=size),
        )

    def store(self, addr: VReg, value: VReg, offset: int = 0, size: int = 8) -> None:
        self.emit(LIRInstr(LIROp.STORE, srcs=(MemRef(addr, offset), value), size=size))

    # --- Moves / constants / addresses ---

    def mov_imm(self, dst: VReg, value: int) -> None:
        self.emit(LIRInstr(LIROp.MOV_IMM, dst=dst, imm=value))

    def mov_label_addr(self, dst: VReg, label: str) -> None:
        self.emit(LIRInstr(LIROp.MOV_LABEL_ADDR, dst=dst, label=label))

    def mov_frame_addr(self, dst: VReg, offset: int) -> None:
        self.emit(LIRInstr(LIROp.MOV_FRAME_ADDR, dst=dst, imm=offset))

    def cast_int_to_f32(self, dst: VReg, src: VReg) -> None:
        self.emit(LIRInstr(LIROp.CAST_INT_TO_F32, dst=dst, srcs=(src,)))

    def cast_int_to_f64(self, dst: VReg, src: VReg) -> None:
        self.emit(LIRInstr(LIROp.CAST_INT_TO_F64, dst=dst, srcs=(src,)))

    def cast_f32_to_int(self, dst: VReg, src: VReg) -> None:
        self.emit(LIRInstr(LIROp.CAST_F32_TO_INT, dst=dst, srcs=(src,)))

    def cast_f64_to_int(self, dst: VReg, src: VReg) -> None:
        self.emit(LIRInstr(LIROp.CAST_F64_TO_INT, dst=dst, srcs=(src,)))

    def cast_f32_to_f64(self, dst: VReg, src: VReg) -> None:
        self.emit(LIRInstr(LIROp.CAST_F32_TO_F64, dst=dst, srcs=(src,)))

    def cast_f64_to_f32(self, dst: VReg, src: VReg) -> None:
        self.emit(LIRInstr(LIROp.CAST_F64_TO_F32, dst=dst, srcs=(src,)))

    def cast_extend(self, dst: VReg, src: VReg, *, size: int, signed: bool) -> None:
        self.emit(
            LIRInstr(LIROp.CAST_EXTEND, dst=dst, srcs=(src,), size=size, signed=signed),
        )

    def cast_truncate(self, dst: VReg, src: VReg, *, size: int, signed: bool) -> None:
        self.emit(
            LIRInstr(
                LIROp.CAST_TRUNCATE,
                dst=dst,
                srcs=(src,),
                size=size,
                signed=signed,
            ),
        )

    def cast_normalize_bool(self, dst: VReg, src: VReg) -> None:
        self.emit(LIRInstr(LIROp.CAST_NORMALIZE_BOOL, dst=dst, srcs=(src,)))

    # --- Control flow ---

    def jmp(self, label: str) -> None:
        self.emit(LIRInstr(LIROp.JMP, label=label))

    def jz(self, cond: VReg, label: str) -> None:
        self.emit(LIRInstr(LIROp.JZ, srcs=(cond,), label=label))

    def jnz(self, cond: VReg, label: str) -> None:
        self.emit(LIRInstr(LIROp.JNZ, srcs=(cond,), label=label))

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
            LIRInstr(
                LIROp.CALL,
                dst=dst,
                srcs=tuple(args or ()),
                label=label,
                call_param_types=param_types,
                call_return_type=return_type,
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
            LIRInstr(
                LIROp.CALL_INDIRECT,
                dst=dst,
                srcs=(ptr, *(args or ())),
                call_param_types=param_types,
                call_return_type=return_type,
            ),
        )

    def ret(self, retval: VReg | None) -> None:
        if retval is not None:
            self.emit(LIRInstr(LIROp.RET, srcs=(retval,)))
            return
        self.emit(LIRInstr(LIROp.RET))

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
            LIRInstr(
                LIROp.SYSCALL,
                dst=dst,
                srcs=(number, *args),
                arg_count=arg_count,
            ),
        )

    def breakpoint(self, imm: int = 0xDEAD) -> None:
        self.emit(LIRInstr(LIROp.BREAKPOINT, imm=imm))

    def raw_asm(self, text: str) -> None:
        self.emit(LIRInstr(LIROp.RAW_ASM, raw=text))

    def comment(self, text: str) -> None:
        self.emit(LIRInstr(LIROp.COMMENT, comment=text))

    def nop(self) -> None:
        self.emit(LIRInstr(LIROp.NOP))
