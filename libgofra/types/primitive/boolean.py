from libgofra.types._base import PrimitiveType


class BoolType(PrimitiveType):
    """Primitive boolean type as 1 byte."""

    size_in_bytes = 1
    alignment = size_in_bytes

    def __repr__(self) -> str:
        return "bool"
