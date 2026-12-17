from __future__ import annotations

from typing import TYPE_CHECKING

from libgofra.codegen.cfg.basic_block import CFGBasicBlock
from libgofra.codegen.cfg.cfg import CFG
from libgofra.codegen.cfg.hir_normalizer import CFGNormalizedOperator
from libgofra.codegen.cfg.terminator import CFGTerminator, CFGTerminatorKind

if TYPE_CHECKING:
    from libgofra.codegen.cfg.types import CFGBlockId, CFGOpIndex


def build_cfg(
    normalized: list[CFGNormalizedOperator],
    *,
    add_exit_block: bool = True,
) -> CFG[CFGNormalizedOperator]:
    leaders = _find_leaders(normalized)
    blocks, op_to_block = _split_into_blocks(normalized, leaders)

    cfg = CFG(
        blocks=blocks,
        entry=0,
        op_to_block=op_to_block,
    )

    _build_edges(cfg)

    if add_exit_block:
        _add_exit_block(cfg)

    return cfg


def _find_leaders(normalized: list[CFGNormalizedOperator]) -> set[CFGOpIndex]:
    leaders: set[CFGOpIndex] = {0}

    for i, n in enumerate(normalized):
        if n.terminator is not None and n.terminator.target is not None:
            leaders.add(n.terminator.target)

        if n.terminator is not None and i + 1 < len(normalized):
            leaders.add(i + 1)

        if n.labels:
            leaders.add(i)

        if n.label_on_next and i + 1 < len(normalized):
            leaders.add(i + 1)

    return leaders


def _split_into_blocks(
    normalized: list[CFGNormalizedOperator],
    leaders: set[CFGOpIndex],
) -> tuple[list[CFGBasicBlock[CFGNormalizedOperator]], dict[CFGOpIndex, CFGBlockId]]:
    sorted_leaders = sorted(leaders)
    blocks: list[CFGBasicBlock[CFGNormalizedOperator]] = []
    op_to_block: dict[CFGOpIndex, CFGBlockId] = {}

    for block_id, start in enumerate(sorted_leaders):
        end = (
            sorted_leaders[block_id + 1]
            if block_id + 1 < len(sorted_leaders)
            else len(normalized)
        )
        block_ops = normalized[start:end]

        terminator: CFGTerminator | None = None
        instrs = list(block_ops)
        if instrs and instrs[-1].terminator is not None:
            terminator = instrs[-1].terminator

        block = CFGBasicBlock[CFGNormalizedOperator](
            id=block_id,
            start=start,
            end=end,
            instructions=instrs,
            terminator=terminator,
        )
        blocks.append(block)

        for idx in range(start, end):
            op_to_block[idx] = block_id

    return blocks, op_to_block


def _build_edges(cfg: CFG) -> None:
    for block in cfg.blocks:
        term = block.terminator

        if term is None:
            next_id = block.id + 1
            if next_id < len(cfg.blocks):
                _add_edge(cfg, block.id, next_id)
            continue

        if term.kind == CFGTerminatorKind.JMP:
            if term.target is not None:
                target_id = cfg.op_to_block[term.target]
                _add_edge(cfg, block.id, target_id)

        elif term.kind in (CFGTerminatorKind.JZ, CFGTerminatorKind.JNZ):
            if term.target is not None:
                target_id = cfg.op_to_block[term.target]
                _add_edge(cfg, block.id, target_id)
            next_id = block.id + 1
            if next_id < len(cfg.blocks):
                _add_edge(cfg, block.id, next_id)

        elif term.kind == CFGTerminatorKind.RET:
            pass

        elif term.kind == CFGTerminatorKind.FLT:
            next_id = block.id + 1
            if next_id < len(cfg.blocks):
                _add_edge(cfg, block.id, next_id)


def _add_edge(cfg: CFG, from_id: CFGBlockId, to_id: CFGBlockId) -> None:
    if from_id == to_id:
        return
    cfg.blocks[from_id].add_successor(to_id)
    cfg.blocks[to_id].add_predecessor(from_id)


def _add_exit_block(cfg: CFG) -> None:
    exit_id = len(cfg.blocks)
    exit_block = CFGBasicBlock(
        id=exit_id,
        start=-1,
        end=-1,
        instructions=[],
        terminator=None,
    )
    cfg.blocks.append(exit_block)
    cfg.exit = exit_id

    for block in cfg.blocks:
        if (
            block.terminator is not None
            and block.terminator.kind == CFGTerminatorKind.RET
        ):
            block.add_successor(exit_id)
            exit_block.add_predecessor(block.id)
