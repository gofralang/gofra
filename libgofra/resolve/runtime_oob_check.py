"""Runtime out-of-bounds check emission for the resolve pass."""

from libgofra.diagnostics import Diagnostic, Severity
from libgofra.hir.module import Module
from libgofra.hir.operator import (
    FunctionCallOperand,
    Operator,
    OperatorType,
)
from libgofra.hir.variable import Variable
from libgofra.lexer.tokens import Token
from libgofra.types._base import Type

from .context import AccessorLoweringContext
from .operators import push_operator

RUNTIME_MODULE_NAME = "runtime"
OOB_PANIC_HANDLER_NAME = "__gofra_runtime_oob_panic"


def resolve_panic_handler_operand(module: Module) -> FunctionCallOperand | None:
    """Resolve the runtime OOB panic handler through the module graph.

    Mirrors the parse-time scope lookup: an explicitly imported `runtime`
    module with a public handler takes precedence, then a handler visible
    inside the module itself.
    """
    runtime_module = module.dependencies.get(RUNTIME_MODULE_NAME)
    if runtime_module is not None:
        handler = runtime_module.functions.get(OOB_PANIC_HANDLER_NAME)
        if handler is not None and handler.is_public:
            return FunctionCallOperand(
                module=runtime_module.as_name,
                func=handler,
            )

    handler = module.functions.get(OOB_PANIC_HANDLER_NAME)
    if handler is not None:
        return FunctionCallOperand(module=None, func=handler)

    return None


def emit_runtime_hir_oob_check(
    operators: list[Operator],
    token: Token,
    index_var: Variable[Type],
    elements_const: int,
    ctx: AccessorLoweringContext,
) -> None:
    """Push operators to perform OOB check at runtime.

    Jumps of the emitted sequence are local to `operators`; the caller rebinds
    them when the expansion is spliced into the function body.

    TODO(@kirillzhosul): Must be reworked into runtime lib?:
    Possibly introduce runtime include library, should requires via something like `require_runtime_function`
    """
    panic_handler = ctx.panic_handler
    if panic_handler is None:
        ctx.diagnostics.report(
            Diagnostic(
                "runtime-panic-handler-not-found",
                severity=Severity.WARNING,
                message=(
                    f"{OOB_PANIC_HANDLER_NAME} were not found inside current scope, "
                    "therefore unable to emit runtime OOB checks"
                ),
            ),
        )
        return

    push_operator(
        operators,
        OperatorType.PUSH_VARIABLE_VALUE,
        token,
        index_var,
    )
    push_operator(
        operators,
        OperatorType.PUSH_INTEGER,
        token,
        elements_const,
    )
    push_operator(operators, OperatorType.COMPARE_GREATER_EQUALS, token)

    if_idx = len(operators)
    push_operator(operators, OperatorType.CONDITIONAL_IF, token)
    push_operator(
        operators,
        OperatorType.FUNCTION_CALL,
        token,
        panic_handler,
    )
    push_operator(operators, OperatorType.CONDITIONAL_END, token)
    operators[if_idx].jumps_to_operator_idx = len(operators) - 1
