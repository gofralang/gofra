from collections.abc import Sequence
from dataclasses import dataclass
from typing import assert_never

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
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
from libgofra.lexer.tokens import TokenLocation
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


@dataclass(frozen=True, slots=True)
class CannotInferTypeFromEmptyArrayError(DiagnosticSpec):
    code = "cannot-infer-type-from-empty-array"

    at: TokenLocation

    def message(self) -> str:
        return "cannot infer type from an empty array literal"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "empty array literal here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "array literals must have at least one element to infer the element type",
        )

    def help(self) -> str | None:
        return "add at least one element to the array literal"


@dataclass(frozen=True, slots=True)
class CannotInferTypeFromAnonymousStructureError(DiagnosticSpec):
    code = "cannot-infer-type-from-anonymous-structure"

    at: TokenLocation

    def message(self) -> str:
        return "cannot infer type from an anonymous structure literal"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "anonymous structure literal here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("structure literals must specify a structure type name",)

    def help(self) -> str | None:
        return "add a structure type name to the structure literal"


@dataclass(frozen=True, slots=True)
class StructureLiteralNameIsNotStructureError(DiagnosticSpec):
    code = "structure-literal-name-is-not-structure"

    name: str
    actual_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"type '{self.name}' used in structure literal is not a structure "
            f"(it is '{self.actual_type_name}')"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "structure literal here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("structure literals must name a structure type",)

    def help(self) -> str | None:
        return "use a structure type name in the structure literal"


@dataclass(frozen=True, slots=True)
class IntegerLiteralTooLargeError(DiagnosticSpec):
    code = "integer-literal-too-large"

    value: int
    at: TokenLocation

    def message(self) -> str:
        return f"integer literal {self.value} does not fit any primitive integer type"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"literal {self.value} here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the value is too large for any known primitive integer type",)

    def help(self) -> str | None:
        return "use a smaller integer literal, or an explicit integer type"


def infer_type_from_literal(
    literal: Literal_T,
    types: TypeRegistry,
    *,
    best_fitting: bool = False,
) -> Type:
    """Infer a type of given literal from its syntactic form."""
    match literal:
        case IntegerLiteral():
            return integer_literal_to_type(literal, best_fitting=best_fitting)
        case FloatLiteral():
            return float_literal_to_type(literal, best_fitting=best_fitting)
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
        raise FatalError(
            CannotInferTypeFromEmptyArrayError(at=literal.token.location),
        )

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
        raise FatalError(
            CannotInferTypeFromAnonymousStructureError(at=literal.token.location),
        )

    structure = types.get(literal.name)
    if structure is None:
        # TODO(@kirillzhosul): Belongs to parser
        raise FatalError(
            UnknownPrimitiveTypeError(
                at=literal.token.location,
                typename=literal.name,
            ),
        )

    if not isinstance(structure, StructureType):
        # TODO(@kirillzhosul): User-facing error
        raise FatalError(
            StructureLiteralNameIsNotStructureError(
                name=literal.name,
                actual_type_name=str(structure),
                at=literal.token.location,
            ),
        )

    return structure


def integer_literal_to_type(
    literal: IntegerLiteral,
    *,
    best_fitting: bool = False,
) -> IntegerType:
    """Try fit given integer to best fit type (e.g 100 to I8, not I64).

    :param literal: Literal whose value will be used for fitting
    """
    if not best_fitting:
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

    raise FatalError(
        IntegerLiteralTooLargeError(
            value=literal.value,
            at=literal.token.location,
        ),
    )


def float_literal_to_type(
    literal: FloatLiteral,
    *,
    best_fitting: bool = False,
) -> FloatType:
    """Try fit given float to best fit type (e.g 100 to I8, not I64).

    :param literal: Literal whose value will be used for fitting
    """
    if not best_fitting:
        return F64Type()

    _ = literal
    # TODO(@kirillzhosul): Proper inference
    return F64Type()
