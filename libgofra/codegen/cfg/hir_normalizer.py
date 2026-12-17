from __future__ import annotations

from dataclasses import dataclass, field

from libgofra.codegen.backends.general import CODEGEN_GOFRA_CONTEXT_LABEL
from libgofra.codegen.cfg.terminator import CFGTerminator, CFGTerminatorKind
from libgofra.hir.operator import Operator, OperatorType


@dataclass(slots=True)
class CFGNormalizedOperator:
    op: Operator
    labels: list[str] = field(default_factory=list)
    terminator: CFGTerminator | None = None
    label_on_next: bool = False


def normalize_hir_operators(
    operators: list[Operator],
    function_name: str,
) -> list[CFGNormalizedOperator]:
    result: list[CFGNormalizedOperator] = []

    for idx, op in enumerate(operators):
        n = CFGNormalizedOperator(op=op)

        if op.type in (OperatorType.CONDITIONAL_DO, OperatorType.CONDITIONAL_IF):
            assert op.jumps_to_operator_idx is not None
            n.terminator = CFGTerminator(
                kind=CFGTerminatorKind.JZ,
                target=op.jumps_to_operator_idx,
            )

        elif op.type == OperatorType.CONDITIONAL_ELSE:
            assert op.jumps_to_operator_idx is not None
            n.terminator = CFGTerminator(
                kind=CFGTerminatorKind.JMP,
                target=op.jumps_to_operator_idx,
            )
            n.label_on_next = True

        elif op.type == OperatorType.CONDITIONAL_END:
            if op.jumps_to_operator_idx is not None:
                n.terminator = CFGTerminator(
                    kind=CFGTerminatorKind.JMP,
                    target=op.jumps_to_operator_idx,
                )
                n.label_on_next = True
            else:
                n.labels.append(_label(function_name, idx))

        elif op.type in (OperatorType.CONDITIONAL_WHILE, OperatorType.CONDITIONAL_FOR):
            n.labels.append(_label(function_name, idx))
            if op.jumps_to_operator_idx is not None:
                n.terminator = CFGTerminator(
                    kind=CFGTerminatorKind.JZ,
                    target=op.jumps_to_operator_idx,
                )

        elif op.type == OperatorType.FUNCTION_RETURN:
            n.terminator = CFGTerminator(kind=CFGTerminatorKind.RET)

        result.append(n)

    for i, n in enumerate(result):
        if n.label_on_next:
            if i + 1 < len(result):
                result[i + 1].labels.append(_label(function_name, i))
            else:
                fake = CFGNormalizedOperator(
                    op=n.op,
                    labels=[_label(function_name, i)],
                )
                result.append(fake)
    return result


def _label(function_name: str, idx: int) -> str:
    return CODEGEN_GOFRA_CONTEXT_LABEL % (function_name, idx)
