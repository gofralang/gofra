from typing import IO, Protocol

from libgofra.codegen.config import CodegenConfig
from libgofra.diagnostics import Diagnostics
from libgofra.hir.module import Module
from libgofra.targets.target import Target


class CodeGeneratorBackend(Protocol):
    """Base code generator backend protocol.

    All backends inherited from this protocol.
    """

    def __init__(
        self,
        target: Target,
        module: Module,
        fd: IO[str],
        diagnostics: Diagnostics,
        config: CodegenConfig,
    ) -> None: ...

    def emit(self) -> None: ...
