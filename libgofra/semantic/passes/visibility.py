from libgofra.diagnostics import Diagnostics
from libgofra.hir.function import Function
from libgofra.hir.module import Module
from libgofra.hir.operator import FunctionCallOperand, OperatorType
from libgofra.hir.variable import Variable
from libgofra.parser.errors.private_symbol_access import PrivateSymbolAccessError


def semantic_check_functions_visibility(
    root: Module,
    module: Module,
) -> Diagnostics:
    # TODO(@kirillzhosul): This must be refactored - as implemented new dependency system, use call graph with module system
    # therefore, optimized with visibility check
    diagnostics = Diagnostics()
    for func in module.executable_functions:
        for op in func.operators:
            if not op.is_call_like:
                continue

            assert isinstance(op.operand, FunctionCallOperand), op.operand
            resolved_symbol = module.resolve_function_dependency(
                op.operand.module,
                op.operand.get_name(),
            )
            if not resolved_symbol:
                continue
            if op.operand.module is not None:
                func_owner_mod = module.dependencies[op.operand.module]
                if not resolved_symbol.is_public and func_owner_mod.path != root.path:
                    diagnostics.report(
                        PrivateSymbolAccessError(
                            defined_at=resolved_symbol.defined_at,
                            symbol="function",
                            symbol_name=resolved_symbol.name,
                            call_site=op.location,
                            target_module=op.operand.module,
                        ),
                    )
                    continue
    for children_module in module.dependencies.values():
        diagnostics.extend(
            semantic_check_functions_visibility(root=root, module=children_module),
        )
    return diagnostics


def semantic_check_variables_visibility(
    root: Module,
    module: Module,
) -> Diagnostics:
    diagnostics = Diagnostics()
    for func in module.executable_functions:
        for op in func.operators:
            if op.type not in (
                OperatorType.PUSH_VARIABLE_ADDRESS,
                OperatorType.PUSH_VARIABLE_VALUE,
            ):
                continue
            assert isinstance(op.operand, Variable), op.operand
            variable = op.operand
            if variable.module is None:
                continue  # local variable, always visible
            if variable.module is module:
                continue  # same module, always visible
            if not variable.is_public and variable.module.path != root.path:
                diagnostics.report(
                    PrivateSymbolAccessError(
                        defined_at=variable.defined_at,
                        symbol="variable",
                        symbol_name=variable.name,
                        call_site=op.location,
                        target_module=variable.module.as_name,
                    ),
                )
    for children in module.dependencies.values():
        diagnostics.extend(
            semantic_check_variables_visibility(root=root, module=children),
        )
    return diagnostics
