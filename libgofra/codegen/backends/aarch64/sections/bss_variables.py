"""AARCH64 uninitialized (BSS) data section emission."""

from __future__ import annotations

from typing import TYPE_CHECKING

from libgofra.codegen.common.uninitialized_data import (
    plan_uninitialized_data_symbols,
)
from libgofra.codegen.sections._factory import SectionType

if TYPE_CHECKING:
    from collections.abc import Mapping

    from libgofra.codegen.asm import AssemblyWriter
    from libgofra.hir.variable import Variable
    from libgofra.types._base import Type


def write_uninitialized_data_section(
    writer: AssemblyWriter,
    variables: Mapping[str, Variable[Type]],
) -> None:
    """Emit the BSS section for variables without initial values."""
    symbols = plan_uninitialized_data_symbols(variables)
    if not symbols:
        return

    writer.section(SectionType.BSS)
    aligned_by: int | None = None
    for symbol in symbols:
        if symbol.alignment != aligned_by:
            writer.directive("align", symbol.alignment)
            aligned_by = symbol.alignment

        if symbol.is_public:
            writer.directive("globl", symbol.label)

        writer.label(symbol.label)
        writer.directive("space", symbol.size)
