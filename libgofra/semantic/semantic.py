from libgofra.exceptions import GofraError
from libgofra.hir.module import Module
from libgofra.semantic.passes.calls import semantic_check_functions_exist
from libgofra.semantic.passes.entry_point import semantic_validate_entry_point
from libgofra.semantic.passes.visibility import semantic_check_functions_visibility


def perform_semantic_validation(
    root_module: Module,
    *,
    is_executable: bool,
    entry_point_name: str,
) -> list[GofraError]:
    errors: list[GofraError] = []
    if is_executable:
        errors.extend(
            semantic_validate_entry_point(
                root_module,
                entry_point_name=entry_point_name,
            ),
        )

    errors.extend(semantic_check_functions_exist(root=root_module, module=root_module))
    errors.extend(
        semantic_check_functions_visibility(root=root_module, module=root_module),
    )
    return errors
