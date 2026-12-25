from collections.abc import Sequence
from typing import Literal, assert_never

from libgofra.types.composite.array import ArrayType
from libgofra.types.composite.function import FunctionType
from libgofra.types.composite.pointer import PointerType
from libgofra.types.composite.structure import StructureType
from libgofra.types.primitive.enums import EnumType

from ._base import PrimitiveType, Type


def is_primitive_type(a: Type) -> bool:
    return isinstance(a, PrimitiveType)


def is_types_same(
    a: Type,
    b: Type,
    *,
    strategy: Literal["strict-same-type", "implicit-byte-size"] = "strict-same-type",
) -> bool:
    match strategy:
        case "strict-same-type":
            return _compare_types_strict_same_type(a, b, set())
        case "implicit-byte-size":
            # TODO(@kirillzhosul): Probably required proper check even for that simple strategy, as I64 is same as *void, but should be generous
            return a.size_in_bytes == b.size_in_bytes
        case _:
            assert_never(strategy)


def _compare_types_strict_same_type(
    a: Type,
    b: Type,
    visited: set[tuple[int, ...]],
) -> bool:
    """Check whether two types are strictly the same type.

    `visited` accumulates pairs of composite objects that are already being
    compared, so cyclic type graphs (e.g self-referencing generic structures)
    terminate: a pair seen again is assumed equal (coinductive equality).
    """
    if a is b:
        return True

    if isinstance(a, EnumType) or isinstance(b, EnumType):
        if isinstance(a, EnumType) and isinstance(b, EnumType):
            return a.name == b.name
        # Enum is currently compatible with any primitive of the same width.
        return a.size_in_bytes == b.size_in_bytes

    if is_primitive_type(a) and is_primitive_type(b):
        # primitives types without narrowing is just check of equality
        return type(a) is type(b)

    # when one type is an primitive it is never comparable to other, complex type
    # e.g pointer and integer is never comparable beside explicit typecast

    if is_primitive_type(a):
        # a -> primitive
        # b -> complex
        return False

    if is_primitive_type(b):
        # a -> complex
        # b -> primitive
        return False

    if isinstance(a, StructureType) and isinstance(b, StructureType):
        if (
            a.name != b.name
            or a.order != b.order
            or a.size_in_bytes != b.size_in_bytes
        ):
            return False

        # Generic instantiations of one generic type may share the same mangled
        # name while carrying different field types (e.g `Pair{int}` vs
        # `Pair{*int}`), so name+order+size alone are not enough: compare
        # fields recursively to keep distinct instantiations distinct.
        pair = tuple(sorted((id(a), id(b))))
        if pair in visited:
            return True
        visited.add(pair)

        return all(
            _compare_types_strict_same_type(
                a.get_field_type(field_name),
                b.get_field_type(field_name),
                visited,
            )
            for field_name in a.order
        )

    if isinstance(a, PointerType) and isinstance(b, PointerType):
        return _compare_types_strict_same_type(
            _try_unwrap_array_element_type(a.points_to),
            _try_unwrap_array_element_type(b.points_to),
            visited,
        )

    if isinstance(a, FunctionType) and isinstance(b, FunctionType):
        if len(a.parameters) != len(b.parameters):
            return False
        for a_t, b_t in zip(a.parameters, b.parameters, strict=True):
            if not _compare_types_strict_same_type(a_t, b_t, visited):
                return False
        return _compare_types_strict_same_type(a.return_type, b.return_type, visited)

    if isinstance(a, ArrayType) and isinstance(b, ArrayType):
        return (
            a.elements_count == b.elements_count
            or (a.elements_count == 0 or b.elements_count == 0)
        ) and _compare_types_strict_same_type(
            a.element_type,
            b.element_type,
            visited,
        )

    return False


def _try_unwrap_array_element_type(x: Type) -> Type:
    if isinstance(x, ArrayType):
        return x.element_type
    return x


def is_typestack_same(a: Sequence[Type], b: Sequence[Type]) -> bool:
    if len(a) != len(b):
        return False
    return all(
        is_types_same(a, b, strategy="strict-same-type")
        for a, b in zip(a, b, strict=True)
    )
