from collections.abc import Generator
from contextlib import contextmanager
from io import TextIOWrapper
from pathlib import Path
from typing import TYPE_CHECKING, assert_never

from libgofra.diagnostics import Diagnostics
from libgofra.hir.module import Module
from libgofra.targets import Target

from .backends import (
    AARCH64CodegenBackend,
    AMD64CodegenBackend,
    CodeGeneratorBackend,
    WASM32CodegenBackend,
)

if TYPE_CHECKING:
    from libgofra.codegen.config import CodegenConfig


def codegen_generate_code(
    output: Path,
    module: Module,
    target: Target,
    config: "CodegenConfig",
) -> Diagnostics:
    """Generate assembly from given program context and specified ARCHxOS pair into given file."""
    backend_cls = _get_backend_for_target(target)

    output.parent.mkdir(
        exist_ok=True,
        parents=True,
    )
    diagnostics = Diagnostics()
    with _temporary_buffer_file(
        output,
        do_buffer_swap_output=config.temporary_file_swap,
    ) as fd:
        backend = backend_cls(
            fd=fd,
            target=target,
            module=module,
            diagnostics=diagnostics,
            config=config,
        )
        backend.emit()

    return diagnostics


def _get_backend_for_target(
    target: Target,
) -> type[CodeGeneratorBackend]:
    """Get code generator backend for the target architecture.

    OS-specific differences are handled inside the backend.
    """
    match target.architecture:
        case "ARM64":
            return AARCH64CodegenBackend
        case "AMD64":
            return AMD64CodegenBackend
        case "WASM32":
            return WASM32CodegenBackend
        case _:
            assert_never(target.architecture)


@contextmanager
def _temporary_buffer_file(
    output: Path,
    *,
    do_buffer_swap_output: bool = True,
) -> Generator[TextIOWrapper]:
    """Open temporary buffer file to write into, then swap it with output one if do_buffer_swap_output."""
    if not do_buffer_swap_output:
        with output.open(mode="w", encoding="UTF-8", newline="\n") as fd:
            yield fd

    tmp = output.with_name(output.name + ".tmp")
    try:
        with tmp.open(mode="w", encoding="UTF-8", newline="\n") as fd:
            yield fd
        tmp.replace(output)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
