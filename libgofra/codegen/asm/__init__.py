"""Generic assembly emission shared by native codegen backends."""

from .model import (
    AsmComment,
    AsmDirective,
    AsmInstruction,
    AsmLabel,
    AsmLine,
    AsmRawInstruction,
    AsmSection,
)
from .peephole import PeepholeConfig
from .writer import AssemblyWriter, BufferedAssemblyWriter

__all__ = [
    "AsmComment",
    "AsmDirective",
    "AsmInstruction",
    "AsmLabel",
    "AsmLine",
    "AsmRawInstruction",
    "AsmSection",
    "AssemblyWriter",
    "BufferedAssemblyWriter",
    "PeepholeConfig",
]
