"""Type system for Gofra.

Does not contains any compile/run-time checks, only type definitions and system itself
Type may be used both in high-level like typecheck system or in low-level one as code generation
"""

from ._base import CompositeType, PrimitiveType, Type
from .composite import (
    ArrayType,
    FunctionType,
    PointerType,
    SliceType,
    StringType,
    UnionType,
)
from .primitive import (
    BoolType,
    CharType,
    EnumType,
    F32Type,
    F64Type,
    FloatType,
    I8Type,
    I16Type,
    I32Type,
    I64Type,
    IntegerType,
    VoidType,
)

__all__ = [
    "ArrayType",
    "BoolType",
    "CharType",
    "CompositeType",
    "EnumType",
    "F32Type",
    "F64Type",
    "FloatType",
    "FunctionType",
    "I8Type",
    "I16Type",
    "I32Type",
    "I64Type",
    "IntegerType",
    "PointerType",
    "PrimitiveType",
    "SliceType",
    "StringType",
    "Type",
    "UnionType",
    "VoidType",
]
