from libgofra.exceptions import GofraError
from libgofra.hir.module import Module
from libgofra.hir.operator import FunctionCallOperand
from libgofra.parser.errors.private_symbol_access import PrivateSymbolAccessError
from libgofra.semantic.errors.uknown_function import UnknownFunctionError


def semantic_check_functions_exist(root: Module, module: Module) -> list[GofraError]:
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
            if resolved_symbol is None:
                errors.append(
                    UnknownFunctionError(
                        at=op.token.location,
                        name=op.operand.get_name(),
                    ),
                )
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
            if resolved_symbol.attrs.inline:
                msg = f"Call to inline function {resolved_symbol.name} (defined at {resolved_symbol.defined_at}) must be resolved inside parser level, but reached up to semantic stage - nor this call was not folded yet! Will emit linkage error (undefined reference to inline definition)"
                raise ValueError(msg)

    for children_module in module.dependencies.values():
        errors.extend(semantic_check_functions_exist(root=root, module=children_module))
    return errors
