"""Primitive types for type system."""

from .boolean import BoolType
from .character import CharType
from .enums import EnumType
from .floats import F32Type, F64Type, FloatType
from .integers import I8Type, I16Type, I32Type, I64Type, IntegerType
from .void import VoidType

__all__ = (
    "BoolType",
    "CharType",
    "EnumType",
    "F32Type",
    "F64Type",
    "FloatType",
    "I8Type",
    "I16Type",
    "I32Type",
    "I64Type",
    "IntegerType",
    "VoidType",
)
