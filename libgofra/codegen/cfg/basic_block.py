from dataclasses import dataclass, field

from libgofra.codegen.cfg.terminator import CFGTerminator, CFGTerminatorKind
from libgofra.codegen.cfg.types import CFGBlockId, CFGOpIndex


@dataclass(slots=True)
class CFGBasicBlock[InstrT]:
    """Basic block of CFG."""

    id: CFGBlockId

    start: CFGOpIndex
    end: CFGOpIndex

    instructions: list[InstrT] = field(default_factory=list)

    terminator: CFGTerminator | None = None

    successors: list[CFGBlockId] = field(default_factory=list)
    predecessors: list[CFGBlockId] = field(default_factory=list)

    is_reachable: bool = True

    def is_entry(self) -> bool:
        return self.id == 0

    def is_exit(self) -> bool:
        return (
            self.terminator is not None
            and self.terminator.kind == CFGTerminatorKind.RET
        )

    def add_successor(self, block_id: CFGBlockId) -> None:
        if block_id not in self.successors:
            self.successors.append(block_id)

    def add_predecessor(self, block_id: CFGBlockId) -> None:
        if block_id not in self.predecessors:
            self.predecessors.append(block_id)
