from collections.abc import Mapping

from libgofra.types import PrimitiveType
from libgofra.types._base import NamedType, Type
from libgofra.types.primitive.integers import IntegerType


class EnumType(IntegerType, NamedType):
    """Primitive enum type backed by its underlying primitive type."""

    underlying_type: Type
    variants: Mapping[str, int | float]

    def __init__(
        self,
        name: str,
        underlying_type: PrimitiveType,
        variants: Mapping[str, int],
    ) -> None:
        self.name = name
        self.underlying_type = underlying_type
        self.variants = variants

        self.size_in_bytes = underlying_type.size_in_bytes
        self.alignment = underlying_type.alignment
        self.is_fp = self.underlying_type.is_fp

    def __repr__(self) -> str:
        return f"enum {self.name}"
