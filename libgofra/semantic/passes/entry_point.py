from libgofra.diagnostics import Diagnostics
from libgofra.hir.module import Module
from libgofra.semantic.errors.entry_point_attributes import (
    EntryPointFunctionAttributesError,
)
from libgofra.semantic.errors.entry_point_parameters_mismatch import (
    EntryPointParametersMismatchError,
)
from libgofra.semantic.errors.entry_point_return_type_mismatch import (
    EntryPointReturnTypeMismatchError,
)
from libgofra.semantic.errors.no_main_entry_function import NoMainEntryFunctionError
from libgofra.types.composite.pointer import PointerType
from libgofra.types.primitive.integers import I64Type


def semantic_validate_entry_point(
    module: Module,
    entry_point_name: str,
) -> Diagnostics:
    """Validate existence and type expectations against entry point for given module.

    assuming it is executable and entry point is required.
    """
    entry_point = module.resolve_function_dependency(None, entry_point_name)

    diagnostics = Diagnostics()

    if not entry_point:
        diagnostics.report(
            NoMainEntryFunctionError(expected_entry_name=entry_point_name),
        )
        return diagnostics

    if entry_point.attrs.external or entry_point.attrs.inline:
        diagnostics.report(
            EntryPointFunctionAttributesError(
                entry_point_name=entry_point.name,
                at=entry_point.defined_at,
            ),
        )

    retval_t = entry_point.return_type
    if entry_point.has_return_value() and not isinstance(retval_t, I64Type):
        diagnostics.report(
            EntryPointReturnTypeMismatchError(
                return_type=retval_t,
                entry_point_name=entry_point.name,
                at=entry_point.defined_at,
            ),
        )

    parameters = entry_point.parameters
    if len(parameters) == 2:
        if not isinstance(parameters[0].type, I64Type) or not isinstance(
            parameters[1].type,
            PointerType,
        ):
            diagnostics.report(
                EntryPointParametersMismatchError(
                    parameters=entry_point.parameter_types,
                    entry_point_name=entry_point.name,
                    at=entry_point.defined_at,
                ),
            )
    elif len(parameters) != 0:
        diagnostics.report(
            EntryPointParametersMismatchError(
                parameters=entry_point.parameter_types,
                entry_point_name=entry_point.name,
                at=entry_point.defined_at,
            ),
        )

    return diagnostics
