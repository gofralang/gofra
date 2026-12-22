"""Linear register allocator over LIR blocks.

The allocator itself is target-independent: a backend describes its register
file with `RegisterFile` (available caller/callee-saved register indices and a
factory which materializes physical registers).
"""

from collections.abc import Callable, Generator, Mapping, Sequence
from dataclasses import dataclass, field

from libgofra.codegen.lir.types import (
    Call,
    CallIndirect,
    LIRBlock,
    LIRInstr,
    RawAsm,
    Ret,
    Syscall,
    instr_dst,
    instr_uses,
)
from libgofra.codegen.registers import Register, RegisterClass
from libgofra.diagnostics import InternalCompilerError


@dataclass(frozen=True, slots=True)
class RegisterFile[R: Register]:
    """Description of registers available to the allocator for one target."""

    caller_saved: Mapping[RegisterClass, Sequence[int]]
    callee_saved: Mapping[RegisterClass, Sequence[int]]
    register_factory: Callable[[RegisterClass, int, int], R]


@dataclass
class RegisterAssignment[R: Register]:
    mapping: dict[int, int]
    register_factory: Callable[[RegisterClass, int, int], R]
    callee_saved: set[R] = field(default_factory=set)

    def __call__(self, v: Register) -> R:
        return self.register_factory(v.cls, self.mapping[v.index], v.bits)


def _uses(ins: LIRInstr) -> Generator[Register]:
    yield from instr_uses(ins)


def _is_call_like(ins: LIRInstr) -> bool:
    # Anything which may clobber caller-saved registers and the link register.
    return isinstance(ins, (Call, CallIndirect, Syscall))


def assign_block_registers[R: Register](
    block: LIRBlock,
    *,
    register_file: RegisterFile[R],
    use_callee_saved: bool = True,
    preassigned: Mapping[int, R] | None = None,
    return_registers: Mapping[RegisterClass, R] | None = None,
) -> RegisterAssignment[R]:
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

    preassigned_map: dict[int, R] = dict(preassigned or {})
    if return_registers:
        # Coalesce the returned value with the ABI return register when it is
        # defined in this block and cannot be clobbered before the return.
        for i, ins in enumerate(instrs):
            if not isinstance(ins, Ret) or ins.val is None:
                continue
            value = ins.val
            target = return_registers.get(value.cls)
            defined_at = defs.get(value.index)
            if target is None or defined_at is None or crosses_call(value.index):
                continue
            if any(isinstance(x, RawAsm) for x in instrs[defined_at + 1 : i]):
                continue
            preassigned_map.setdefault(value.index, target)

    caller_free = {
        cls: list(register_file.caller_saved.get(cls, ())) for cls in RegisterClass
    }
    callee_free = {
        cls: (
            list(register_file.callee_saved.get(cls, ()))
            if use_callee_saved
            else []
        )
        for cls in RegisterClass
    }
    mapping: dict[int, int] = {
        index: register.index for index, register in preassigned_map.items()
    }
    cls_of: dict[int, RegisterClass] = {
        index: register.cls for index, register in preassigned_map.items()
    }
    allocated_in_callee: dict[int, bool] = {}
    used_callee_saved: set[R] = set()

    def release(v: Register) -> None:
        if v.index in preassigned_map:
            return
        pool = callee_free if allocated_in_callee[v.index] else caller_free
        pool[cls_of[v.index]].append(mapping[v.index])

    for i, ins in enumerate(instrs):
        used_here = set(_uses(ins))

        for v in used_here:
            if last_use.get(v.index) == i:
                release(v)

        d = instr_dst(ins)
        if d is not None and d.index not in preassigned_map:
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
                    register_file.register_factory(d.cls, register_index, 64),
                )

        if d is not None and last_use.get(d.index) == i:  # noqa: SIM102
            if d.index not in used_here:
                release(d)

    return RegisterAssignment(
        mapping,
        register_file.register_factory,
        callee_saved=used_callee_saved,
    )
