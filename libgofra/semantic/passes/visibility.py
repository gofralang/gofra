from libgofra.exceptions import GofraError
from libgofra.hir.module import Module
from libgofra.hir.operator import FunctionCallOperand
from libgofra.parser.errors.private_symbol_access import PrivateSymbolAccessError


def semantic_check_functions_visibility(
    root: Module,
    module: Module,
) -> list[GofraError]:
    # TODO(@kirillzhosul): This must be refactored - as implemented new dependency system, use call graph with module system
    # therefore, optimized with visibility check
    errors: list[GofraError] = []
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
                    errors.append(
                        PrivateSymbolAccessError(
                            defined_at=resolved_symbol.defined_at,
                            symbol_name=resolved_symbol.name,
                            call_site=op.location,
                            target_module=op.operand.module,
                        ),
                    )
                    continue
    for children_module in module.dependencies.values():
        errors.extend(
            semantic_check_functions_visibility(root=root, module=children_module),
        )
    return errors
