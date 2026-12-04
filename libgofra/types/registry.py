from libgofra.types.composite.string import StringType
from libgofra.types.generics import GenericParametrizedType
from libgofra.types.primitive.boolean import BoolType
from libgofra.types.primitive.character import CharType
from libgofra.types.primitive.floats import F32Type, F64Type
from libgofra.types.primitive.integers import I8Type, I16Type, I32Type, I64Type
from libgofra.types.primitive.void import VoidType

from ._base import Type


class TypeRegistry(dict[str, Type | GenericParametrizedType]):
    """Container for all known types (both concrete and generic ones).

    Used for user-level reference to types by their known names if this is primitive type (and composite ones, althrough they usually have name field).
    """

    def copy(self) -> "TypeRegistry":
        return TypeRegistry(super().copy())

    def register_alias(self, name: str, type: Type | GenericParametrizedType) -> None:
        """Add aliased name with the type into registry."""
        self[name] = type

    def register_type(self, type: Type | GenericParametrizedType) -> None:
        """Add type into registry with its type name as alias."""
        self[repr(type)] = type


def build_default_type_registry() -> TypeRegistry:
    """Construct new type registry with compiler known types."""
    types = TypeRegistry()

    # Integer
    types.register_alias("int", I64Type())  # Alias
    types.register_type(I64Type())
    types.register_type(I32Type())
    types.register_type(I16Type())
    types.register_type(I8Type())

    # Float
    types.register_alias("float", F64Type())  # Alias
    types.register_type(F64Type())
    types.register_type(F32Type())

    # General
    types.register_type(CharType())
    types.register_type(VoidType())
    types.register_type(BoolType())

    # Complex
    types.register_type(StringType())

    return types
