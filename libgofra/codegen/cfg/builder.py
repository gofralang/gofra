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
) -> CFG[CFGNormalizedOperator]:
    leaders = _find_leaders(normalized)
    blocks, op_to_block = _split_into_blocks(normalized, leaders)

    cfg = CFG(
        blocks=blocks,
        entry=0,
        op_to_block=op_to_block,
    )

    _build_edges(cfg)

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

        if term and term.target is not None:
            _add_edge(cfg, block.id, cfg.op_to_block[term.target])
        if (
            term is None
            or term.kind
            in (
                CFGTerminatorKind.FLT,
                CFGTerminatorKind.JZ,
                CFGTerminatorKind.JNZ,
            )
        ) and block.id + 1 < len(cfg.blocks):
            _add_edge(cfg, block.id, block.id + 1)


def _add_edge(cfg: CFG, from_id: CFGBlockId, to_id: CFGBlockId) -> None:
    cfg.blocks[from_id].add_successor(to_id)
    cfg.blocks[to_id].add_predecessor(from_id)
