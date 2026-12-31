from libgofra.diagnostics import Diagnostic, FatalError, Severity
from libgofra.diagnostics.model import Label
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
from libgofra.hir.module import Module
from libgofra.hir.variable import Variable
from libgofra.types import ArrayType, BoolType, CharType, PointerType, Type
from libgofra.types.composite.string import StringType
from libgofra.types.composite.structure import StructureType
from libgofra.types.primitive.floats import F32Type, F64Type
from libgofra.types.primitive.integers import IntegerType


def validate_literal_initializer_against_type(
    literal: Literal_T,
    type: Type,
    module: Module,
) -> None:
    match (literal, type):
        case (IntegerLiteral(), IntegerType() | CharType()):
            validate_numeric_literal_fits_type(type, literal)
        case (FloatLiteral(), F64Type()):
            pass
        case (FloatLiteral(), F32Type()):
            pass
        case (CharacterLiteral(), IntegerType() | CharType()):
            validate_numeric_literal_fits_type(type, literal)
        case (BooleanLiteral(), BoolType()):
            pass
        case (IntegerLiteral(value=value, token=token), BoolType()):
            if value not in (0, 1):
                raise FatalError(
                    Diagnostic(
                        code="bool-type-initializer-invariant",
                        severity=Severity.ERROR,
                        message="Invariant boolean integer initializer value",
                        notes=(
                            f"Expected value for boolean type but got invariant integer value {value}",
                            "Expected value is 0 and 1",
                        ),
                        help="Change type to proper integer or value to 0/1",
                        labels=(
                            Label(
                                span=token.location,
                                message="value here",
                                primary=True,
                            ),
                        ),
                    ),
                )
        case (StructureLiteral(token=token, fields=fields, name=name), StructureType()):
            abnormals_fields = set(fields.keys()).difference(type.natural_fields)
            if abnormals_fields:
                raise FatalError(
                    Diagnostic(
                        code="struct-initializer-abnormal-fields",
                        severity=Severity.ERROR,
                        message=f"Abnormal field(s) for structure initializer: {', '.join(abnormals_fields)}",
                        labels=(
                            Label(
                                span=token.location,
                                message="initializer starts here",
                                primary=True,
                            ),
                        ),
                        help="Remove abnormal field(s) or add them to structure",
                    ),
                )
            if name is not None and name != type.name:
                raise FatalError(
                    Diagnostic(
                        code="struct-initializer-mismatched-typename",
                        message="Mismatched structure typename",
                        severity=Severity.ERROR,
                        help="Drop initializer typename or use same one as holder type",
                        notes=(f"Initializer type belongs to '{type}'",),
                        labels=(Label(span=token.location, message="Typename here"),),
                    ),
                )
            missing_fields = set(type.natural_fields).difference(fields.keys())
            if missing_fields:
                raise FatalError(
                    Diagnostic(
                        code="struct-initializer-missing-fields",
                        severity=Severity.ERROR,
                        message=f"Missing field(s) for structure initializer: {', '.join(missing_fields)}",
                        labels=(
                            Label(
                                span=token.location,
                                message="initializer starts here",
                                primary=True,
                            ),
                        ),
                        help="Add missing field(s)",
                    ),
                )

            for field_name, field_literal in fields.items():
                field_type = type.get_field_type(field_name)
                validate_literal_initializer_against_type(
                    field_literal,
                    field_type,
                    module,
                )
        case (
            ArrayLiteral(token=token, elements=elements, default=default),
            ArrayType(),
        ):
            flat = type.flatten()

            if len(elements) > flat.elements_count:
                raise FatalError(
                    Diagnostic(
                        code="array-initializer-overflow",
                        message=f"Array initializer got {len(elements)} elements, while expected up to {type.elements_count}!",
                        severity=Severity.ERROR,
                        notes=(f"Array type size is {flat} (flattened from {type})",),
                        help="Specify proper array type size",
                        labels=(
                            Label(span=token.location, message="initializer here"),
                        ),
                    ),
                )

            for element in elements:
                validate_literal_initializer_against_type(
                    element,
                    flat.element_type,
                    module,
                )

            if default:
                validate_literal_initializer_against_type(
                    default,
                    flat.element_type,
                    module,
                )

        case (StringLiteral(), PointerType(points_to=StringType())):
            pass
        case _:
            raise FatalError(
                Diagnostic(
                    code="initiializer-type-mismatch",
                    severity=Severity.ERROR,
                    message=f"Expected literal matching type {type} but got literal {literal}",
                    labels=(
                        Label(span=literal.token.location, message="Initializer here"),
                    ),
                ),
            )


def validate_variable_initializer(variable: Variable[Type], module: Module) -> None:
    if variable.initial_value is None:
        return  # No initializer

    validate_literal_initializer_against_type(
        variable.initial_value,
        variable.type,
        module,
    )


def validate_numeric_literal_fits_type(
    t: Type,
    literal: CharacterLiteral | IntegerLiteral,
) -> None:
    bits = t.size_in_bytes * 8
    lo, hi = -(2 ** (bits - 1)), 2 ** (bits - 1) - 1
    if lo <= literal.value <= hi:
        return

    raise FatalError(
        Diagnostic(
            code="initializer-value-does-not-fit-type",
            severity=Severity.ERROR,
            message="Value does not fit type",
            notes=(f"Type {t} range is {lo}..{hi}", f"Value is {literal.value}"),
            help="Change type to one that can hold that value or clamp value to current type",
            labels=(Label(span=literal.token.location),),
        ),
    )
