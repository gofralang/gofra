"""Composite types for type system."""

from .array import ArrayType
from .function import FunctionType
from .pointer import PointerType
from .slice import SliceType
from .string import StringType
from .structure import StructureType
from .union import UnionType

__all__ = (
    "ArrayType",
    "FunctionType",
    "PointerType",
    "SliceType",
    "StringType",
    "StructureType",
    "UnionType",
)
