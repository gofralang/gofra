from abc import ABC, abstractmethod
from typing import IO

from libgofra.codegen.abi import ABI
from libgofra.codegen.common.string_pool import StringPool
from libgofra.codegen.config import CodegenConfig
from libgofra.diagnostics import Diagnostics
from libgofra.hir.module import Module
from libgofra.targets.target import Target


class CodeGeneratorBackend[A: ABI](ABC):
    """Base code generator backend protocol.

    All backends inherited from this protocol.
    """

    abi: A
    target: Target
    module: Module
    fd: IO[str]
    diagnostics: Diagnostics
    config: CodegenConfig
    string_pool: StringPool

    def __init__(
        self,
        target: Target,
        module: Module,
        fd: IO[str],
        diagnostics: Diagnostics,
        config: CodegenConfig,
    ) -> None:
        self.target = target
        self.module = module
        self.fd = fd
        self.diagnostics = diagnostics
        self.config = config
        self.abi = self._resolve_abi(target)
        self.string_pool = StringPool(scope=module.as_name)

    @abstractmethod
    def _resolve_abi(self, target: Target) -> A:
        """Select ABI for the target (raise FatalError if unsupported)."""

    @abstractmethod
    def emit(self) -> None: ...
