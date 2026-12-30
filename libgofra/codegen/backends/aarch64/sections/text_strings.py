from __future__ import annotations

from typing import TYPE_CHECKING

from libgofra.codegen.common.string_pool import escape_asm_quoted_string
from libgofra.codegen.sections._factory import SectionType

if TYPE_CHECKING:
    from libgofra.codegen.asm import AssemblyWriter
    from libgofra.codegen.common.string_pool import StringPool


def write_text_string_section(
    writer: AssemblyWriter,
    strings: StringPool,
    *,
    reference_suffix: str,
) -> None:
    """Emit text section with pure string text.

    :param reference_suffix: Append to each string symbol as it may overlap with real structure of string.
    """
    if strings.is_empty():
        return
    writer.section(SectionType.STRINGS)
    for data, name in strings.items():
        writer.label(f"{name}{reference_suffix}")
        writer.directive("asciz", f'"{escape_asm_quoted_string(data)}"')
