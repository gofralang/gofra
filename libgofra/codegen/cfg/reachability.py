from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from libgofra.codegen.cfg.cfg import CFG
    from libgofra.codegen.cfg.hir_normalizer import CFGNormalizedOperator
    from libgofra.codegen.cfg.types import CFGBlockId


def find_reachable_blocks(
    cfg: CFG[CFGNormalizedOperator],
) -> set[CFGBlockId]:
    """Return set of block ids reachable from cfg.entry via successors."""
    reachable: set[CFGBlockId] = set()
    stack: list[CFGBlockId] = [cfg.entry]

    while stack:
        block_id = stack.pop()
        if block_id in reachable:
            continue
        if block_id < 0 or block_id >= len(cfg.blocks):
            continue
        reachable.add(block_id)
        stack.extend(cfg.blocks[block_id].successors)

    return reachable


def mark_reachable_blocks(
    cfg: CFG[CFGNormalizedOperator],
) -> set[CFGBlockId]:
    """Mark blocks as reachable/unreachable and return reachable set.

    Requires CFGBasicBlock.is_reachable field.
    """
    reachable = find_reachable_blocks(cfg)
    for block in cfg.blocks:
        block.is_reachable = block.id in reachable
    return reachable
