from libgofra.hir.function import Function
from libgofra.hir.operator import OperatorType
from libgofra.hir.variable import (
    Variable,
)
from libgofra.lexer.tokens import Token, TokenType
from libgofra.parser._context import ParserContext


def emit_runtime_hir_oob_check(
    context: ParserContext,
    token: Token,
    index_var: Variable,
    elements_const: int,
) -> None:
    """Push operators to perform OOB check at runtime.

    TODO(@kirillzhosul): Must be reworked into runtime lib?:
    Possibly introduce runtime include library, should requires via something like `require_runtime_function`
    """
    assert context.config.runtime.oob_checks
    panic = context.scope.lookup("eprint_fatal")
    if panic is None or not isinstance(panic, Function):
        msg = "Cannot do runtime array oob check unless stdlib (`eprint_fatal`) is available for panic"
        raise ValueError(msg)
    panic_msg = "Runtime OOB error: tried to access array with out-of-bounds index, step into debugger for help!\\n"
    context.push_new_operator(
        OperatorType.PUSH_VARIABLE_VALUE,
        token,
        operand=index_var,
    )
    context.push_new_operator(
        OperatorType.PUSH_INTEGER,
        operand=elements_const,
        token=token,
    )
    context.push_new_operator(OperatorType.COMPARE_GREATER_EQUALS, token)
    context.push_new_operator(OperatorType.CONDITIONAL_IF, token, is_contextual=True)
    if True:
        context.push_new_operator(
            OperatorType.PUSH_STRING,
            operand=panic_msg,
            token=Token(
                type=TokenType.STRING,
                text=f'"{panic_msg}"',
                value=panic_msg,
                location=token.location,
            ),
        )
        context.push_new_operator(
            OperatorType.FUNCTION_CALL,
            token=token,
            operand="eprint_fatal",
        )
    context.push_new_operator(OperatorType.CONDITIONAL_END, token=token)
    _, if_op, _ = context.pop_context_stack()
    if_op.jumps_to_operator_idx = context.current_operator - 1
