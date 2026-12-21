"""Simple memory-to-register promotion for leaf function parameters.

The pass is intentionally conservative:

- only leaf functions (no calls/syscalls/raw asm) are handled, so ABI argument
  registers are never clobbered;
- only read-only parameters are promoted;
- a parameter is promoted only when its frame slot is accessed exclusively via
  `MovFrameAddr` + `Load`, never by address-taking or stores.

Promoted loads are rewritten to alias the ABI register directly, which lets the
allocator drop the temporary entirely.
"""

from collections import defaultdict
from dataclasses import dataclass, field

from libgofra.codegen.abi import AARCH64ABI
from libgofra.codegen.backends.aarch64.abi_call_convention import (
    aarch64_abi_argument_target_registers,
)
from libgofra.codegen.backends.aarch64.registers import AArch64Register
from libgofra.codegen.common.frame import build_local_variables_frame_offsets
from libgofra.codegen.lir.types import (
    Call,
    CallIndirect,
    LIRBlock,
    Load,
    MovFrameAddr,
    RawAsm,
    Store,
    Syscall,
    instr_uses,
)
from libgofra.codegen.registers import RegisterClass
from libgofra.hir.function import Function


@dataclass(slots=True)
class ParameterPromotion:
    promoted: set[str] = field(default_factory=set)
    # block id -> (vreg index -> physical ABI register)
    preassigned: dict[int, dict[int, AArch64Register]] = field(default_factory=dict)

    @property
    def is_empty(self) -> bool:
        return not self.promoted


def promote_leaf_parameters(
    blocks: list[LIRBlock],
    function: Function,
    abi: AARCH64ABI,
) -> ParameterPromotion:
    result = ParameterPromotion()

    if function.attrs.naked or not function.parameters:
        return result

    for block in blocks:
        for ins in block.instructions:
            if isinstance(ins, (Call, CallIndirect, Syscall, RawAsm)):
                return result

    offsets = build_local_variables_frame_offsets(function.variables).offsets
    targets = aarch64_abi_argument_target_registers(abi, function.parameter_types)

    # Local variable initializers use X0 as a scratch register in the
    # prologue, so a promoted parameter living in X0 would be clobbered before
    # its first use.
    has_initializers = any(
        variable.initial_value is not None for variable in function.variables.values()
    )

    target_by_offset: dict[int, AArch64Register] = {}
    name_by_offset: dict[int, str] = {}
    for parameter, target in zip(function.parameters, targets, strict=True):
        if parameter.name == "_" or target is None:
            continue
        if parameter.name not in offsets:
            continue
        if parameter.type.size_in_bytes > 8:
            continue
        assert isinstance(target, AArch64Register)
        if (
            has_initializers
            and target.cls is RegisterClass.GP
            and target.index == 0
        ):
            continue
        offset = offsets[parameter.name]
        target_by_offset[offset] = target
        name_by_offset[offset] = parameter.name

    if not target_by_offset:
        return result

    directly_accessed: dict[int, bool] = defaultdict(lambda: True)
    has_load: dict[int, bool] = defaultdict(bool)
    has_store: dict[int, bool] = defaultdict(bool)

    for block in blocks:
        address_slots: dict[int, int] = {}
        for ins in block.instructions:
            if isinstance(ins, MovFrameAddr) and ins.offset in target_by_offset:
                address_slots[ins.dst.index] = ins.offset

        for ins in block.instructions:
            for value in instr_uses(ins):
                offset = address_slots.get(value.index)
                if offset is None:
                    continue
                if isinstance(ins, Load) and ins.addr == value and ins.offset == 0:
                    has_load[offset] = True
                    continue
                if isinstance(ins, Store) and ins.addr == value and ins.offset == 0:
                    has_store[offset] = True
                    directly_accessed[offset] = False
                    continue
                directly_accessed[offset] = False

    promotable = {
        offset
        for offset in target_by_offset
        if directly_accessed[offset] and has_load[offset] and not has_store[offset]
    }
    if not promotable:
        return result

    for block in blocks:
        rewritten = []
        address_slots: dict[int, int] = {}
        for ins in block.instructions:
            if isinstance(ins, MovFrameAddr) and ins.offset in promotable:
                address_slots[ins.dst.index] = ins.offset
                continue
            if (
                isinstance(ins, Load)
                and ins.addr.index in address_slots
                and ins.offset == 0
            ):
                offset = address_slots[ins.addr.index]
                result.preassigned.setdefault(block.id, {})[ins.dst.index] = (
                    target_by_offset[offset]
                )
                continue
            rewritten.append(ins)
        block.instructions = rewritten

    result.promoted = {name_by_offset[offset] for offset in promotable}
    return result
