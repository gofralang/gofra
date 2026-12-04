from libgofra.types._base import PrimitiveType


class FloatType(PrimitiveType):
    """Any float type of Gofra."""

    is_fp = True


class F64Type(FloatType):
    """Float of size 64 bits."""

    size_in_bytes = 8
    alignment = size_in_bytes

    is_fp = True

    def __repr__(self) -> str:
        return "f64"


class F32Type(FloatType):
    """Float of size 32 bits."""

    size_in_bytes = 4
    alignment = size_in_bytes

    def __repr__(self) -> str:
        return "f32"
