from libgofra.diagnostics import Severity
from libgofra.diagnostics.model import Diagnostic
from libgofra.hir.function import Function
from libgofra.hir.module import Module
from libgofra.hir.operator import FunctionCallOperand, OperatorType
from libgofra.hir.variable import (
    Variable,
)
from libgofra.lexer.tokens import Token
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
    if not context.config.runtime.oob_checks:
        # User not enabled runtime out-of-bounds checks
        return

    panic_handler = _resolve_panic_handler(
        context,
        runtime_module_name="runtime",
        handler_name="__gofra_runtime_oob_panic",
    )

    if not panic_handler:
        context.report(
            Diagnostic(
                "runtime-panic-handler-not-found",
                severity=Severity.WARNING,
                message="__gofra_runtime_oob_panic were not found inside current scope, therefore unable to emit runtime OOB checks",
            ),
        )
        return

    panic_handler_operand = FunctionCallOperand(
        module=panic_handler[0].as_name if panic_handler[0] else None,
        func=panic_handler[1],
    )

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
    context.push_new_operator(
        OperatorType.FUNCTION_CALL,
        token=token,
        operand=panic_handler_operand,
    )
    context.push_new_operator(OperatorType.CONDITIONAL_END, token=token)
    if_op = context.pop_context_stack()[1]
    if_op.jumps_to_operator_idx = context.current_operator - 1


def _resolve_panic_handler(
    context: ParserContext,
    runtime_module_name: str = "runtime",
    handler_name: str = "__gofra_runtime_panic",
) -> tuple[Module | None, Function] | None:
    runtime_module = context.scope.lookup(runtime_module_name)
    if (
        isinstance(runtime_module, Module)
        and (handler_func := runtime_module.functions.get(handler_name))
        and handler_func.is_public
    ):
        return runtime_module, handler_func

    if (handler_func := context.scope.lookup(handler_name)) and isinstance(
        handler_func,
        Function,
    ):
        return None, handler_func

    return None
