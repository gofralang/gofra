from libgofra.types._base import PrimitiveType


class CharType(PrimitiveType):
    """Primitive character type as 1 byte."""

    size_in_bytes = 1
    alignment = size_in_bytes

    def __repr__(self) -> str:
        return "char"
