"""Resolve pass: expansion of syntactic HIR placeholders into concrete operators.

The parser emits `ACCESSOR_EXPR` placeholders for variable accessor chains
without resolving any types. This pass walks each function's operator list,
resolves the accessor chains (types, strides, OOB checks, dereferences) and
splices the resulting concrete operators back into the list, re-binding the
absolute jump indices that the parser backpatched during parsing.
"""

from libgofra.config.model import Config
from libgofra.diagnostics import Diagnostics
from libgofra.hir.function import Function
from libgofra.hir.module import Module
from libgofra.hir.operator import (
    AccessorExprSpec,
    Operator,
    OperatorType,
)

from .accessors import AccessorLoweringContext, resolve_accessor_expr
from .runtime_oob_check import resolve_panic_handler_operand


def resolve_module_operators(module: Module, config: Config) -> Diagnostics:
    """Expand all accessor expression placeholders inside a module functions."""
    diagnostics = Diagnostics()
    ctx = AccessorLoweringContext(
        config=config,
        panic_handler=resolve_panic_handler_operand(module),
        diagnostics=diagnostics,
    )

    for function in module.functions.values():
        if function.attrs.external:
            # External symbols have no compile-time known executable operators
            continue

        _resolve_function_operators(function, ctx)

    return diagnostics


def _resolve_function_operators(
    function: Function,
    ctx: AccessorLoweringContext,
) -> None:
    old_operators = list(function.operators)
    if not any(
        operator.type is OperatorType.ACCESSOR_EXPR
        for operator in old_operators
    ):
        return

    # Resolve all expansions and build the old-position -> new-position map.
    # Expansions are computed first because splicing shifts every following
    # position, while parser-backpatched jumps are absolute indices.
    expansions: dict[int, list[Operator]] = {}
    old_to_new: dict[int, int] = {}
    next_new_idx = 0
    for old_idx, old_operator in enumerate(old_operators):
        if old_operator.type is not OperatorType.ACCESSOR_EXPR:
            old_to_new[old_idx] = next_new_idx
            next_new_idx += 1
            continue

        assert isinstance(old_operator.operand, AccessorExprSpec)
        expansion = resolve_accessor_expr(old_operator.operand, ctx)
        assert expansion, (
            f"accessor expression expansion must produce operators: {old_operator.location}"
        )
        expansions[old_idx] = expansion
        old_to_new[old_idx] = next_new_idx
        next_new_idx += len(expansion)

    resolved: list[Operator] = []
    for old_idx, old_operator in enumerate(old_operators):
        if old_idx in expansions:
            base_idx = len(resolved)
            for expansion_operator in expansions[old_idx]:
                if expansion_operator.jumps_to_operator_idx is not None:
                    # Internal jumps (e.g runtime OOB checks) are local to the
                    # expansion and are rebased onto the function body here
                    expansion_operator.jumps_to_operator_idx = (
                        base_idx + expansion_operator.jumps_to_operator_idx
                    )
                resolved.append(expansion_operator)
            continue

        jumps_to = old_operator.jumps_to_operator_idx
        resolved.append(
            Operator(
                type=old_operator.type,
                token=old_operator.token,
                operand=old_operator.operand,
                tc_meta=old_operator.tc_meta,
                # Copy the operator instead of mutating it in place: operators
                # of inlined functions are shared between the callee body and
                # every caller list, and each list must keep its own jump
                # indices consistent
                jumps_to_operator_idx=(
                    old_to_new[jumps_to] if jumps_to is not None else None
                ),
            ),
        )

    function.operators[:] = resolved
