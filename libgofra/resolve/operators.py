"""Small helper for building HIR operators inside the resolve pass."""

from libgofra.hir.operator import (
    FunctionCallOperand,
    Operator,
    OperatorType,
    StructAccessor,
)
from libgofra.hir.variable import Variable
from libgofra.lexer.tokens import Token
from libgofra.types._base import Type


def push_operator(
    operators: list[Operator],
    type: OperatorType,
    token: Token,
    operand: (
        float | str | Type | StructAccessor | FunctionCallOperand | Variable[Type] | None
    ) = None,
) -> Operator:
    """Append a new operator to `operators`.

    Resolve-pass counterpart of `ParserContext.push_new_operator` (without the
    parser context stack): expansions are built into a local list first and
    then spliced into the function body by the resolve pass.
    """
    operator = Operator(
        type=type,
        token=token,
        operand=operand,
    )
    operators.append(operator)
    return operator
