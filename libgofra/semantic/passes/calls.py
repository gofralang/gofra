from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import (
    Diagnostics,
    DiagnosticSpec,
    FatalError,
    Label,
)
from libgofra.hir.module import Module
from libgofra.hir.operator import FunctionCallOperand
from libgofra.lexer.tokens import TokenLocation
from libgofra.parser.errors.private_symbol_access import PrivateSymbolAccessError
from libgofra.semantic.errors.uknown_function import UnknownFunctionError


@dataclass(frozen=True, slots=True)
class InlineFunctionNotFoldedError(DiagnosticSpec):
    code = "inline-function-not-folded"

    name: str
    defined_at: TokenLocation
    call_at: TokenLocation

    def message(self) -> str:
        return f"inline function '{self.name}' was not folded at the parser stage"

    def labels(self) -> Sequence[Label]:
        return (
            Label(self.call_at, "inline call reached the semantic stage", primary=True),
            Label(self.defined_at, "inline function defined here"),
        )

    def notes(self) -> Sequence[str]:
        return (
            "calls to inline functions must be expanded by the parser",
            (
                "this call was not folded, so linkage will fail with an "
                "undefined reference to the inline definition"
            ),
        )

    def help(self) -> str | None:
        return None


def semantic_check_functions_exist(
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
            if resolved_symbol is None:
                diagnostics.report(
                    UnknownFunctionError(
                        at=op.token.location,
                        name=op.operand.get_name(),
                    ),
                )
                continue
            if op.operand.module is not None:
                func_owner_mod = module.dependencies[op.operand.module]
                if not resolved_symbol.is_public and func_owner_mod.path != root.path:
                    diagnostics.report(
                        PrivateSymbolAccessError(
                            defined_at=resolved_symbol.defined_at,
                            symbol_name=resolved_symbol.name,
                            call_site=op.location,
                            target_module=op.operand.module,
                        ),
                    )
                    continue
            if resolved_symbol.attrs.inline:
                raise FatalError(
                    InlineFunctionNotFoldedError(
                        name=resolved_symbol.name,
                        defined_at=resolved_symbol.defined_at,
                        call_at=op.location,
                    ),
                )

    for children_module in module.dependencies.values():
        diagnostics.extend(
            semantic_check_functions_exist(root=root, module=children_module),
        )
    return diagnostics
