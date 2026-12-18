from collections.abc import Generator
from dataclasses import dataclass

from libgofra.codegen.backends.aarch64.registers import (
    FP_POOL,
    GP_POOL,
    AArch64Register,
)
from libgofra.codegen.lir.types import LIRBlock, LIRInstr, MemRef
from libgofra.codegen.registers import Register, RegisterClass, VirtualRegister
from libgofra.diagnostics import InternalCompilerError


@dataclass
class RegisterAssignment:
    mapping: dict[int, int]

    def __call__(self, v: Register) -> AArch64Register:
        return AArch64Register(v.cls, index=self.mapping[v.index], bits=v.bits)


def _uses(ins: LIRInstr) -> Generator[VirtualRegister]:
    for s in ins.srcs:
        if isinstance(s, MemRef):
            yield s.base
        elif isinstance(s, Register):
            yield s


def assign_block_registers(block: LIRBlock) -> RegisterAssignment:
    instrs = [*block.instructions]
    if block.terminator is not None:
        instrs.append(block.terminator)

    last_use: dict[int, int] = {}
    for i, ins in enumerate(instrs):
        for v in _uses(ins):
            last_use[v.index] = i

    for i, ins in enumerate(instrs):
        if ins.dst is not None:
            last_use.setdefault(ins.dst.index, i)

    free = {
        RegisterClass.GP: list(GP_POOL),
        RegisterClass.FP: list(FP_POOL),
    }
    mapping: dict[int, int] = {}
    cls_of: dict[int, RegisterClass] = {}

    def release(v: Register) -> None:
        free[cls_of[v.index]].append(mapping[v.index])

    for i, ins in enumerate(instrs):
        used_here = set(_uses(ins))

        for v in used_here:
            if last_use.get(v.index) == i:
                release(v)

        if ins.dst is not None:
            pool = free[ins.dst.cls]
            if not pool:
                msg = (
                    f"out of registers in block {block.id}: "
                    f"spilling is not implemented (instr {i}: {ins})"
                )
                raise InternalCompilerError(msg)
            mapping[ins.dst.index] = pool.pop(0)
            cls_of[ins.dst.index] = ins.dst.cls

        if ins.dst is not None and last_use.get(ins.dst.index) == i:  # noqa: SIM102
            if ins.dst.index not in used_here:
                release(ins.dst)

    return RegisterAssignment(mapping)
