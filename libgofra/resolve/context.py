"""Shared lowering context for the resolve pass."""

from dataclasses import dataclass

from libgofra.config.model import Config
from libgofra.diagnostics import Diagnostics
from libgofra.hir.operator import FunctionCallOperand


@dataclass(frozen=True, slots=True)
class AccessorLoweringContext:
    """Everything the accessor lowering needs on top of the syntactic spec."""

    config: Config
    panic_handler: FunctionCallOperand | None
    diagnostics: Diagnostics
