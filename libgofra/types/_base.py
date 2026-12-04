from typing import Protocol, runtime_checkable


@runtime_checkable
class Type(Protocol):
    """Any type of Gofra."""

    size_in_bytes: int
    alignment: int = 1
    is_fp: bool = False


class NamedType(Type):
    """Any type that has user defined name (e.g struct, enum as they must hold a name)."""

    name: str


class PrimitiveType(Type):
    """Any primitive type of Gofra (Number, Boolean, Void, etc.)."""


class CompositeType(Type):
    """Any composite type of Gofra (Struct, Pointer, Array, etc.)."""
