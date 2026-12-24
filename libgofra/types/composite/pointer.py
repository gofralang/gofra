from enum import Enum, auto

from libgofra.types._base import CompositeType, Type


class PointerMemoryLocation(Enum):
    """Location in memory of the data which pointer points to."""

    STACK = auto()  # Procedure local
    STATIC = auto()  # Static BSS/DATA
    STATIC_READONLY = auto()  # Static strings (*), with read-only flag


class PointerType(CompositeType):
    """Type that holds memory address to data of some type."""

    points_to: Type
    size_in_bytes: int = 8  # Wide pointers as being on 64-bits machine
    alignment: int = size_in_bytes

    memory_location: PointerMemoryLocation | None = None

    def __init__(
        self,
        points_to: Type,
        memory_location: PointerMemoryLocation | None = None,
    ) -> None:
        self.points_to = points_to
        self.memory_location = memory_location

    @property
    def is_read_only_memory(self) -> bool:
        """Is this pointer points to memory with read-only flags."""
        return self.memory_location == PointerMemoryLocation.STATIC_READONLY

    def __repr__(self) -> str:
        return f"*{self.points_to}"


class AggregateRefType(PointerType):
    """Pointer standing in for an aggregate value passed by value.

    The operand stack carries the address of the aggregate (invisible-reference
    convention used for aggregates larger than 16 bytes), while call-argument
    matching treats it as the underlying value type. Being a subclass of
    `PointerType`, it keeps working seamlessly wherever plain pointers are expected.
    """

    def __repr__(self) -> str:
        return f"aggregate-ref {self.points_to}"
