from __future__ import annotations

from typing import TYPE_CHECKING

from libgofra.codegen.cfg.diagnostics import GofraCFGValidationError
from libgofra.codegen.cfg.terminator import CFGTerminatorKind

if TYPE_CHECKING:
    from libgofra.codegen.cfg.cfg import CFG
    from libgofra.codegen.cfg.hir_normalizer import CFGNormalizedOperator
    from libgofra.diagnostics import Diagnostics


def report_cfg_validation_issues(
    diagnostics: Diagnostics,
    cfg: CFG[CFGNormalizedOperator],
    *,
    function_name: str,
) -> None:
    """Validate CFG and report issues via diagnostics."""
    _check_entry(diagnostics, cfg, function_name)
    _check_exit(diagnostics, cfg, function_name)
    _check_block_ids(diagnostics, cfg, function_name)
    _check_successors_predecessors(diagnostics, cfg, function_name)
    _check_terminators(diagnostics, cfg, function_name)
    _check_fallthrough(diagnostics, cfg, function_name)
    _check_op_to_block(diagnostics, cfg, function_name)
    _check_reachability(diagnostics, cfg, function_name)


def _report(
    diagnostics: Diagnostics,
    function_name: str,
    block_id: int | None,
    reason: str,
) -> None:
    diagnostics.report(
        GofraCFGValidationError(
            function_name=function_name,
            block_id=block_id,
            reason=reason,
        ),
    )


def _check_entry(
    diagnostics: Diagnostics,
    cfg: CFG[CFGNormalizedOperator],
    function_name: str,
) -> None:
    if not cfg.blocks:
        _report(diagnostics, function_name, None, "CFG has no blocks")
        return
    if cfg.entry < 0 or cfg.entry >= len(cfg.blocks):
        _report(
            diagnostics,
            function_name,
            None,
            f"entry block id {cfg.entry} out of range (blocks: {len(cfg.blocks)})",
        )


def _check_exit(
    diagnostics: Diagnostics,
    cfg: CFG[CFGNormalizedOperator],
    function_name: str,
) -> None:
    if cfg.exit is None:
        return
    if cfg.exit < 0 or cfg.exit >= len(cfg.blocks):
        _report(
            diagnostics,
            function_name,
            None,
            f"exit block id {cfg.exit} out of range (blocks: {len(cfg.blocks)})",
        )


def _check_block_ids(
    diagnostics: Diagnostics,
    cfg: CFG[CFGNormalizedOperator],
    function_name: str,
) -> None:
    for index, block in enumerate(cfg.blocks):
        if block.id != index:
            _report(
                diagnostics,
                function_name,
                block.id,
                f"block id {block.id} != its index {index} in cfg.blocks",
            )


def _check_successors_predecessors(
    diagnostics: Diagnostics,
    cfg: CFG[CFGNormalizedOperator],
    function_name: str,
) -> None:
    n = len(cfg.blocks)

    for block in cfg.blocks:
        for succ_id in block.successors:
            if succ_id < 0 or succ_id >= n:
                _report(
                    diagnostics,
                    function_name,
                    block.id,
                    f"successor {succ_id} out of range (blocks: {n})",
                )
                continue
            succ = cfg.blocks[succ_id]
            if block.id not in succ.predecessors:
                _report(
                    diagnostics,
                    function_name,
                    block.id,
                    f"successor {succ_id} has no back-reference in its predecessors",
                )

        for pred_id in block.predecessors:
            if pred_id < 0 or pred_id >= n:
                _report(
                    diagnostics,
                    function_name,
                    block.id,
                    f"predecessor {pred_id} out of range (blocks: {n})",
                )
                continue
            pred = cfg.blocks[pred_id]
            if block.id not in pred.successors:
                _report(
                    diagnostics,
                    function_name,
                    block.id,
                    f"predecessor {pred_id} has no forward-reference in its successors",
                )

        if len(block.successors) != len(set(block.successors)):
            _report(diagnostics, function_name, block.id, "duplicate successors")
        if len(block.predecessors) != len(set(block.predecessors)):
            _report(diagnostics, function_name, block.id, "duplicate predecessors")


def _check_terminators(
    diagnostics: Diagnostics,
    cfg: CFG[CFGNormalizedOperator],
    function_name: str,
) -> None:
    for block in cfg.blocks:
        term = block.terminator
        if term is None:
            continue
        if term.kind in (
            CFGTerminatorKind.JMP,
            CFGTerminatorKind.JZ,
            CFGTerminatorKind.JNZ,
        ):
            if term.target is None:
                _report(
                    diagnostics,
                    function_name,
                    block.id,
                    f"{term.kind.name} terminator without target",
                )
                continue
            if term.target not in cfg.op_to_block:
                _report(
                    diagnostics,
                    function_name,
                    block.id,
                    f"{term.kind.name} target {term.target} not in op_to_block",
                )


def _check_reachability(
    diagnostics: Diagnostics,
    cfg: CFG[CFGNormalizedOperator],
    function_name: str,
) -> None:
    for block in cfg.blocks:
        if not block.is_reachable:
            continue
        for succ_id in block.successors:
            if succ_id < 0 or succ_id >= len(cfg.blocks):
                continue
            if not cfg.blocks[succ_id].is_reachable:
                _report(
                    diagnostics,
                    function_name,
                    block.id,
                    f"reachable block has unreachable successor {succ_id}",
                )


def _check_fallthrough(
    diagnostics: Diagnostics,
    cfg: CFG[CFGNormalizedOperator],
    function_name: str,
) -> None:
    for block in cfg.blocks:
        if block.terminator is not None:
            continue
        next_id = block.id + 1
        if next_id >= len(cfg.blocks):
            continue
        if next_id not in block.successors:
            _report(
                diagnostics,
                function_name,
                block.id,
                f"block has no terminator and no fallthrough to block {next_id}",
            )


def _check_op_to_block(
    diagnostics: Diagnostics,
    cfg: CFG[CFGNormalizedOperator],
    function_name: str,
) -> None:
    n = len(cfg.blocks)

    for block in cfg.blocks:
        for op_idx in range(block.start, block.end):
            if op_idx < 0:
                continue
            mapped = cfg.op_to_block.get(op_idx)
            if mapped is None:
                _report(
                    diagnostics,
                    function_name,
                    block.id,
                    f"op_index {op_idx} in block range {block.start}..{block.end} "
                    f"not in op_to_block",
                )
            elif mapped != block.id:
                _report(
                    diagnostics,
                    function_name,
                    block.id,
                    f"op_to_block[{op_idx}] = {mapped}, expected {block.id}",
                )

    for op_idx, block_id in cfg.op_to_block.items():
        if block_id < 0 or block_id >= n:
            _report(
                diagnostics,
                function_name,
                None,
                f"op_to_block[{op_idx}] = {block_id} out of range (blocks: {n})",
            )
