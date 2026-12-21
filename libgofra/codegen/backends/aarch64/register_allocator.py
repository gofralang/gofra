from collections.abc import Generator
from dataclasses import dataclass, field

from libgofra.codegen.backends.aarch64.registers import (
    FP_CALLEE_SAVED_POOL,
    FP_CALLER_SAVED_POOL,
    GP_CALLEE_SAVED_POOL,
    GP_CALLER_SAVED_POOL,
    AArch64Register,
)
from libgofra.codegen.lir.types import (
    Call,
    CallIndirect,
    LIRBlock,
    LIRInstr,
    Syscall,
    instr_dst,
    instr_uses,
)
from libgofra.codegen.registers import Register, RegisterClass
from libgofra.diagnostics import InternalCompilerError


@dataclass
class RegisterAssignment:
    mapping: dict[int, int]
    callee_saved: set[AArch64Register] = field(default_factory=set)

    def __call__(self, v: Register) -> AArch64Register:
        return AArch64Register(v.cls, index=self.mapping[v.index], bits=v.bits)


def _uses(ins: LIRInstr) -> Generator[Register]:
    yield from instr_uses(ins)


def _is_call_like(ins: LIRInstr) -> bool:
    # Anything which may clobber caller-saved registers and the link register.
    return isinstance(ins, (Call, CallIndirect, Syscall))


def assign_block_registers(
    block: LIRBlock,
    *,
    use_callee_saved: bool = True,
) -> RegisterAssignment:
    instrs = [*block.instructions]
    if block.terminator is not None:
        instrs.append(block.terminator)

    defs: dict[int, int] = {}
    last_use: dict[int, int] = {}
    for i, ins in enumerate(instrs):
        d = instr_dst(ins)
        if d is not None:
            defs[d.index] = i
        for v in _uses(ins):
            last_use[v.index] = i

    call_indices = [i for i, ins in enumerate(instrs) if _is_call_like(ins)]

    def crosses_call(index: int) -> bool:
        defined_at = defs.get(index)
        used_until = last_use.get(index)
        if defined_at is None or used_until is None:
            return False
        return any(defined_at < call_at < used_until for call_at in call_indices)

    caller_free = {
        RegisterClass.GP: list(GP_CALLER_SAVED_POOL),
        RegisterClass.FP: list(FP_CALLER_SAVED_POOL),
    }
    callee_free = {
        RegisterClass.GP: list(GP_CALLEE_SAVED_POOL) if use_callee_saved else [],
        RegisterClass.FP: list(FP_CALLEE_SAVED_POOL) if use_callee_saved else [],
    }
    mapping: dict[int, int] = {}
    cls_of: dict[int, RegisterClass] = {}
    allocated_in_callee: dict[int, bool] = {}
    used_callee_saved: set[AArch64Register] = set()

    def release(v: Register) -> None:
        pool = callee_free if allocated_in_callee[v.index] else caller_free
        pool[cls_of[v.index]].append(mapping[v.index])

    for i, ins in enumerate(instrs):
        used_here = set(_uses(ins))

        for v in used_here:
            if last_use.get(v.index) == i:
                release(v)

        d = instr_dst(ins)
        if d is not None:
            must_survive_call = crosses_call(d.index)
            if must_survive_call:
                pool = callee_free[d.cls]
                in_callee = True
            elif caller_free[d.cls]:
                pool = caller_free[d.cls]
                in_callee = False
            else:
                pool = callee_free[d.cls]
                in_callee = True

            if not pool:
                msg = (
                    f"out of registers in block {block.id}: "
                    f"spilling is not implemented (instr {i}: {ins})"
                )
                raise InternalCompilerError(msg)
            register_index = pool.pop(0)
            mapping[d.index] = register_index
            cls_of[d.index] = d.cls
            allocated_in_callee[d.index] = in_callee
            if in_callee:
                used_callee_saved.add(
                    AArch64Register(d.cls, index=register_index, bits=64),
                )

        if d is not None and last_use.get(d.index) == i:  # noqa: SIM102
            if d.index not in used_here:
                release(d)

    return RegisterAssignment(mapping, callee_saved=used_callee_saved)
