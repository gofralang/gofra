from collections.abc import Iterator
from dataclasses import dataclass, field

from libgofra.codegen.cfg.basic_block import CFGBasicBlock
from libgofra.codegen.cfg.types import CFGBlockId, CFGOpIndex


@dataclass(frozen=False)
class CFG[InstrT]:
    blocks: list[CFGBasicBlock[InstrT]]
    entry: CFGBlockId
    exit: CFGBlockId | None = None
    op_to_block: dict[CFGOpIndex, CFGBlockId] = field(default_factory=dict)

    def block(self, block_id: CFGBlockId) -> CFGBasicBlock[InstrT]:
        return self.blocks[block_id]

    def block_of_op(self, op_index: CFGOpIndex) -> CFGBlockId:
        return self.op_to_block[op_index]

    def successors_of(self, block_id: CFGBlockId) -> list[CFGBlockId]:
        return self.blocks[block_id].successors

    def predecessors_of(self, block_id: CFGBlockId) -> list[CFGBlockId]:
        return self.blocks[block_id].predecessors

    def __iter__(self) -> Iterator[CFGBasicBlock[InstrT]]:
        return iter(self.blocks)

    def __len__(self) -> int:
        return len(self.blocks)
