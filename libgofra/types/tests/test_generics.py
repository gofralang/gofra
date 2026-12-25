from libgofra.types.composite.pointer import PointerType
from libgofra.types.generics import (
    GenericFunctionType,
    GenericParameter,
    GenericParameterKind,
    GenericPointerType,
    get_generic_type_parameters_count,
)
from libgofra.types.primitive.integers import I64Type


def _type_param(name: str) -> GenericParameter:
    return GenericParameter(name=name, kind=GenericParameterKind.TYPE_PARAM)


def test_generic_function_type_counts_type_parameter() -> None:
    # Regression: get_generic_type_parameters had no GenericFunctionType case,
    # so generic function type aliases always reported 0 parameters and could
    # never be instantiated.
    t = GenericFunctionType(return_value=_type_param("T"), parameters=[])
    assert get_generic_type_parameters_count(t) == 1


def test_generic_function_type_counts_deduplicated_parameters() -> None:
    t = GenericFunctionType(
        return_value=_type_param("T"),
        parameters=[GenericPointerType(points_to=_type_param("T"))],
    )
    assert get_generic_type_parameters_count(t) == 1


def test_generic_function_type_counts_multiple_parameters() -> None:
    t = GenericFunctionType(
        return_value=_type_param("T"),
        parameters=[_type_param("U"), PointerType(points_to=I64Type())],
    )
    assert get_generic_type_parameters_count(t) == 2


def test_concrete_function_type_has_no_parameters() -> None:
    t = GenericFunctionType(return_value=I64Type(), parameters=[I64Type()])
    assert get_generic_type_parameters_count(t) == 0
