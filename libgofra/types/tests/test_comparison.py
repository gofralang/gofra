from libgofra.types._base import Type
from libgofra.types.comparison import is_types_same
from libgofra.types.composite.pointer import PointerType
from libgofra.types.composite.structure import StructureType
from libgofra.types.primitive.integers import I64Type


def _struct(
    name: str,
    fields: dict[str, Type],
    order: list[str] | None = None,
) -> StructureType:
    return StructureType(
        name=name,
        methods={},
        fields=fields,
        order=order if order is not None else list(fields),
        is_packed=False,
    )


def _self_cyclic_struct(name: str) -> StructureType:
    """Build `struct name { next *name }` graph via the public backpatch API."""
    node = _struct(name, {})
    node.backpatch({"next": PointerType(points_to=node)}, ["next"])
    return node


def test_same_object_is_same() -> None:
    a = _struct("Point", {"x": I64Type(), "y": I64Type()})
    assert is_types_same(a, a)


def test_structurally_equal_distinct_objects_are_same() -> None:
    # Two separate instantiation sites of the same generic must stay compatible
    a = _struct("Pair", {"a": I64Type()})
    b = _struct("Pair", {"a": I64Type()})
    assert is_types_same(a, b)


def test_same_name_different_field_types_are_distinct() -> None:
    # Regression: generic instantiations share the mangled name; comparing by
    # name+order+size only confused `Pair{int}` with `Pair{*int}` (soundness).
    a = _struct("Pair", {"a": I64Type()})
    b = _struct("Pair", {"a": PointerType(points_to=I64Type())})
    assert not is_types_same(a, b)
    assert not is_types_same(b, a)


def test_nominal_structs_with_same_shape_are_distinct() -> None:
    # Plain structs remain nominal: identical layout under different names
    # must not be merged.
    a = _struct("Point", {"x": I64Type(), "y": I64Type()})
    b = _struct("Vec2", {"x": I64Type(), "y": I64Type()})
    assert not is_types_same(a, b)


def test_nested_struct_fields_are_compared() -> None:
    inner_a = _struct("Inner", {"v": I64Type()})
    inner_b = _struct("Inner", {"v": PointerType(points_to=I64Type())})
    outer_a = _struct("Outer", {"inner": inner_a})
    outer_b = _struct("Outer", {"inner": inner_b})
    assert not is_types_same(outer_a, outer_b)
    assert is_types_same(
        outer_a,
        _struct("Outer", {"inner": _struct("Inner", {"v": I64Type()})}),
    )


def test_cyclic_structs_with_same_shape_are_same() -> None:
    # Comparison must terminate on cyclic type graphs (visited-set guard).
    a = _self_cyclic_struct("Node")
    b = _self_cyclic_struct("Node")
    assert is_types_same(a, a)
    assert is_types_same(a, b)


def test_cyclic_structs_with_different_field_types_are_distinct() -> None:
    a = _self_cyclic_struct("Node")
    b = _struct("Node", {"next": PointerType(points_to=I64Type())})
    assert not is_types_same(a, b)
    assert not is_types_same(b, a)
