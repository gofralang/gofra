from typing import assert_never

from libgofra.feature_flags import FEATURE_BEST_FITTING_NUMBER_INFERENCE
from libgofra.hir.literals import (
    ArrayLiteral,
    BooleanLiteral,
    CharacterLiteral,
    FloatLiteral,
    IntegerLiteral,
    Literal_T,
    StringLiteral,
    StructureLiteral,
)
from libgofra.parser.errors.unknown_primitive_type import UnknownPrimitiveTypeError
from libgofra.types._base import Type
from libgofra.types.composite.array import ArrayType
from libgofra.types.composite.pointer import PointerMemoryLocation, PointerType
from libgofra.types.composite.string import StringType
from libgofra.types.composite.structure import StructureType
from libgofra.types.primitive.boolean import BoolType
from libgofra.types.primitive.character import CharType
from libgofra.types.primitive.floats import F64Type, FloatType
from libgofra.types.primitive.integers import (
    I8Type,
    I16Type,
    I32Type,
    I64Type,
    IntegerType,
)
from libgofra.types.registry import TypeRegistry


def infer_type_from_literal(literal: Literal_T, types: TypeRegistry) -> Type:
    """Infer a type of given literal from its syntactic form."""
    match literal:
        case IntegerLiteral():
            return integer_literal_to_type(literal)
        case FloatLiteral():
            return float_literal_to_type(literal)
        case CharacterLiteral():
            return CharType()
        case BooleanLiteral():
            return BoolType()
        case StructureLiteral():
            return structure_literal_to_type(types, literal)
        case ArrayLiteral():
            return array_literal_to_type(types, literal)
        case StringLiteral():
            return PointerType(
                points_to=StringType(),
                memory_location=PointerMemoryLocation.STATIC,  # It is a literal, so it will be allocated statically
            )
        case _:
            assert_never(literal)


def array_literal_to_type(types: TypeRegistry, literal: ArrayLiteral) -> ArrayType:
    """Transform array literal into array type by first element type."""
    if not literal.elements:
        msg = f"Empty array! Cannot infer type from array literal with no elements at {literal.token.location}"
        raise ValueError(msg)

    element_type = infer_type_from_literal(literal.elements[0], types)
    elements_count = len(literal.elements)
    return ArrayType(element_type=element_type, elements_count=elements_count)


def structure_literal_to_type(
    types: TypeRegistry,
    literal: StructureLiteral,
) -> StructureType:
    """Transform structure literal into specified type by specified name."""
    if not literal.name:
        # TODO(@kirillzhosul): User-facing error
        msg = f"Inference from anonymous structure! Cannot infer type from structure literal with no specified name at {literal.token.location}!"
        raise ValueError(msg)

    structure = types.get(literal.name)
    if structure is None:
        # TODO(@kirillzhosul): Belongs to parser
        raise UnknownPrimitiveTypeError(
            at=literal.token.location,
            typename=literal.name,
        )

    if not isinstance(structure, StructureType):
        # TODO(@kirillzhosul): User-facing error
        msg = f"Not an structure type! Specified type name {literal.name} ({structure}) belongs to a non structure type at {literal.token.location}"
        raise ValueError(msg)

    return structure


def integer_literal_to_type(literal: IntegerLiteral) -> IntegerType:
    """Try fit given integer to best fit type (e.g 100 to I8, not I64).

    :param literal: Literal whose value will be used for fitting
    """
    if not FEATURE_BEST_FITTING_NUMBER_INFERENCE:
        return I64Type()

    int_types: list[IntegerType] = [
        I8Type(),
        I16Type(),
        I32Type(),
        I64Type(),
    ]
    for t in int_types:
        if literal.value > 0:
            if literal.value <= t.signed_max:
                return t
        elif literal.value >= t.signed_min:
            return t

    msg = f"Excessive integer! Cannot infer type that fits literal {literal.value}, it's too large for any known primitive integer type! Occured at {literal.token.location}"
    raise ValueError(msg)


def float_literal_to_type(literal: FloatLiteral) -> FloatType:
    """Try fit given float to best fit type (e.g 100 to I8, not I64).

    :param literal: Literal whose value will be used for fitting
    """
    if not FEATURE_BEST_FITTING_NUMBER_INFERENCE:
        return F64Type()

    _ = literal
    # TODO(@kirillzhosul): Proper inference
    return F64Type()
