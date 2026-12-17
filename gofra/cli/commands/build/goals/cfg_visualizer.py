from __future__ import annotations

import sys
from enum import StrEnum
from typing import TYPE_CHECKING, Literal, NoReturn

from gofra.cli.output import cli_fatal_abort
from libgofra.codegen.cfg.builder import build_cfg
from libgofra.codegen.cfg.hir_normalizer import normalize_hir_operators
from libgofra.codegen.cfg.terminator import CFGTerminator, CFGTerminatorKind
from libgofra.diagnostics import FatalError
from libgofra.frontend.modules.loader import load_module_graph
from libgofra.hir.operator import FunctionCallOperand
from libgofra.hir.variable import Variable
from libgofra.lexer.tokens import TokenLocation
from libgofra.preprocessor.macros import registry_from_raw_definitions

if TYPE_CHECKING:
    from gofra.cli.commands.build.arguments import BuildArguments
    from libgofra.codegen.cfg.basic_block import CFGBasicBlock
    from libgofra.codegen.cfg.cfg import CFG
    from libgofra.codegen.cfg.hir_normalizer import CFGNormalizedOperator
    from libgofra.hir.function import Function
    from libgofra.hir.module import Module


class DotBlockColor(StrEnum):
    DEFAULT = "white"
    ENTRY = "lightblue"
    EXIT = "lightgray"
    UNREACHABLE = "mistyrose"
    LOOP_HEADER = "lightyellow"


def cli_perform_cfg_goal(args: BuildArguments) -> NoReturn:
    assert args.cfg_only, "Cannot perform CFG goal with no CFG set!"

    if args.output_file_is_specified:
        return cli_fatal_abort(
            text="Output file has no effect for call graph only goal, please pipe output via posix pipe (`>`) into desired file!",
        )

    macros_registry = registry_from_raw_definitions(
        location=TokenLocation.cli(),
        definitions=args.definitions,
    ).inject_propagated_defaults(target=args.target)

    module, diagnostics = load_module_graph(
        args.source_filepath,
        args.include_paths,
        macros=macros_registry,
        config=args.to_config(),
    )

    if diagnostics.has_errors:
        raise FatalError(diagnostics.errors[0])

    output = _cfg_for_module(module)
    print(output)
    return sys.exit(0)


def _cfg_for_module(module: Module) -> str:
    lines: list[str] = []
    lines.append("digraph CFG {")
    lines.append("  rankdir=TB;")
    lines.append('  node [shape=box, style=filled, fontname="Courier"];')
    lines.append('  edge [fontname="Courier", fontsize=10];')
    lines.append("")

    for function in module.executable_functions:
        cfg = _build_cfg_for_function(function)
        lines.append(_cfg_to_dot_cluster(cfg, cluster_name=function.name))

    lines.append("}")
    return "\n".join(lines)


def _cfg_to_dot_cluster(
    cfg: CFG[CFGNormalizedOperator],
    *,
    cluster_name: str,
    show_instrs: bool = True,
) -> str:
    prefix = f"{cluster_name}_"
    lines: list[str] = []

    lines.append(f"  subgraph cluster_{cluster_name} {{")
    lines.append(f'    label="{cluster_name}";')
    lines.append('    style="rounded";')
    lines.append('    color="gray";')
    lines.append("")

    for block in cfg.blocks:
        fillcolor = _get_block_color(block, cfg)
        style = _get_block_style(block)
        label = _format_block_label(block, show_instrs=show_instrs)
        node_id = f"{prefix}b{block.id}"
        lines.append(
            f'    "{node_id}" [label="{label}", style="{style}", fillcolor="{fillcolor}"];',
        )

    lines.append("")

    for block in cfg.blocks:
        for succ_id in block.successors:
            succ = cfg.blocks[succ_id]
            edge_style = _get_edge_style(block, succ)
            arrowhead = _get_edge_arrowhead(block, succ)
            label = _get_edge_label(block, succ)
            label_part = f', label="{label}"' if label else ""
            lines.append(
                f'    "{prefix}b{block.id}" -> "{prefix}b{succ.id}" '
                f'[style="{edge_style}", arrowhead="{arrowhead}"{label_part}];',
            )

    lines.append("  }")
    return "\n".join(lines)


def _build_cfg_for_function(function: Function) -> CFG:
    normalized = normalize_hir_operators(list(function.operators), function.name)
    return build_cfg(normalized)


def cfg_to_dot_format(
    cfg: CFG[CFGNormalizedOperator],
    *,
    digraph_name: str = "CFG",
    show_instrs: bool = True,
) -> str:
    lines: list[str] = []
    lines.append("digraph %s {" % digraph_name)
    lines.append("  rankdir=TB;")
    lines.append('  node [shape=box, style=filled, fontname="Courier"];')
    lines.append('  edge [fontname="Courier", fontsize=10];')

    for block in cfg.blocks:
        fillcolor = _get_block_color(block, cfg)
        style = _get_block_style(block)
        label = _format_block_label(block, show_instrs=show_instrs)
        lines.append(
            f'  "b{block.id}" [label="{label}", style="{style}", fillcolor="{fillcolor}"];',
        )

    for block in cfg.blocks:
        for succ_id in block.successors:
            succ = cfg.blocks[succ_id]
            edge_style = _get_edge_style(block, succ)
            arrowhead = _get_edge_arrowhead(block, succ)
            label = _get_edge_label(block, succ)
            label_part = f', label="{label}"' if label else ""
            lines.append(
                f'  "b{block.id}" -> "b{succ.id}" '
                f'[style="{edge_style}", arrowhead="{arrowhead}"{label_part}];',
            )

    lines.append("}")
    return "\n".join(lines)


def _get_block_color(
    block: CFGBasicBlock,
    cfg: CFG[CFGNormalizedOperator],
) -> DotBlockColor:
    if block.id == cfg.entry:
        return DotBlockColor.ENTRY
    if cfg.exit is not None and block.id == cfg.exit:
        return DotBlockColor.EXIT
    if block.is_exit():
        return DotBlockColor.EXIT
    if not block.predecessors and block.id != cfg.entry:
        return DotBlockColor.UNREACHABLE
    if block.id in _find_loop_headers(cfg):
        return DotBlockColor.LOOP_HEADER
    return DotBlockColor.DEFAULT


def _get_block_style(
    block: CFGBasicBlock[CFGNormalizedOperator],
) -> Literal["filled", "dashed"]:
    if block.id == 0:
        return "filled"
    return "filled"


def _get_edge_style(
    block: CFGBasicBlock,
    succ: CFGBasicBlock[CFGNormalizedOperator],
) -> Literal["solid", "dashed"]:
    term = block.terminator
    if term is None:
        return "solid"
    if term.kind in (CFGTerminatorKind.JZ, CFGTerminatorKind.JNZ):
        if succ.id == block.id + 1:
            return "dashed"
        return "solid"
    if term.kind == CFGTerminatorKind.JMP:
        return "solid"
    return "solid"


def _get_edge_arrowhead(
    block: CFGBasicBlock[CFGNormalizedOperator],
    succ: CFGBasicBlock[CFGNormalizedOperator],
) -> Literal["normal", "empty"]:
    term = block.terminator
    if term is None:
        return "empty"
    if (
        term.kind in (CFGTerminatorKind.JZ, CFGTerminatorKind.JNZ)
        and succ.id == block.id + 1
    ):
        return "empty"
    return "normal"


def _get_edge_label(
    block: CFGBasicBlock[CFGNormalizedOperator],
    succ: CFGBasicBlock[CFGNormalizedOperator],
) -> str | None:
    term = block.terminator
    if term is None:
        return "fall"
    if term.kind in (CFGTerminatorKind.JZ, CFGTerminatorKind.JNZ):
        if succ.id == block.id + 1:
            return "fall"
        return "branch"
    if term.kind == CFGTerminatorKind.JMP:
        return None
    return None


def _find_loop_headers(cfg: CFG[CFGNormalizedOperator]) -> set[int]:
    headers: set[int] = set()
    for block in cfg.blocks:
        for p in block.predecessors:
            if p >= block.id:
                headers.add(block.id)
                break
    return headers


def _format_block_label(
    block: CFGBasicBlock[CFGNormalizedOperator],
    *,
    show_instrs: bool,
) -> str:
    parts: list[str] = [f"<b>block {block.id}</b>"]

    if show_instrs:
        for ins in block.instructions:
            escaped = _format_instr(ins).replace('"', '\\"')
            parts.append(escaped)

    if block.terminator is not None:
        escaped = _format_terminator(block.terminator).replace('"', '\\"')
        parts.append(f"<b>{escaped}</b>")

    return "\\l".join(parts) + "\\l"


def _format_instr(ins: CFGNormalizedOperator) -> str:
    op = ins.op
    op_type = op.type
    name = op_type.name if hasattr(op_type, "name") else str(op_type)
    operand = getattr(op, "operand", None)
    if operand is None:
        return name
    if isinstance(operand, int):
        return f"{name} {operand}"
    if isinstance(operand, str):
        return f"{name} {operand!r}"
    if isinstance(operand, Variable):
        return f"{name} {operand.name}"
    if isinstance(operand, FunctionCallOperand):
        return f"{name} {operand.get_name()}"
    return f"{name} {operand!r}"


def _format_terminator(term: CFGTerminator) -> str:
    if term.kind == CFGTerminatorKind.RET:
        return "ret"
    if term.kind == CFGTerminatorKind.JMP:
        return f"jmp {term.target}"
    if term.kind in (CFGTerminatorKind.JZ, CFGTerminatorKind.JNZ):
        return f"{term.kind.name.lower()} {term.target}"
    return term.kind.name
