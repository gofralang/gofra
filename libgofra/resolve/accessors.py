"""Type resolution and lowering of syntactic accessor expressions into HIR operators.

This is the type-resolving half of the former parser `variable_accessor` logic:
the parser now only produces the syntactic `AccessorExprSpec`, while this module
resolves the types along the accessor chain (indexable types, strides,
compile-time OOB, pointer dereferences, field types) and emits the concrete
address-arithmetic operators.
"""

from typing import assert_never

from libgofra.diagnostics import FatalError
from libgofra.hir.literals import IntegerLiteral
from libgofra.hir.operator import (
    AccessorExprSpec,
    FieldAccessor,
    IndexAccessor,
    Operator,
    OperatorType,
)
from libgofra.hir.variable import Variable
from libgofra.lexer.tokens import Token, TokenLocation
from libgofra.types._base import Type
from libgofra.types.composite.array import ArrayType
from libgofra.types.composite.pointer import AggregateRefType, PointerType
from libgofra.types.composite.slice import SliceType
from libgofra.types.composite.structure import StructureType
from libgofra.types.composite.union import UnionType
from libgofra.types.primitive.character import CharType
from libgofra.types.primitive.integers import IntegerType

from .context import AccessorLoweringContext
from .errors import (
    CompositeByValueRequiresAArch64Error,
    ExpressionResultExceedsStackCellError,
    FieldAccessOnNonAggregateTypeError,
    IndexOutOfBoundError,
    IndexWithZeroStrideError,
    NonIntegerIndexError,
    NotIndexableError,
    ReferenceToConstantVariableError,
    UnknownFieldAccessorError,
)
from .operators import push_operator
from .runtime_oob_check import emit_runtime_hir_oob_check


def resolve_accessor_expr(
    spec: AccessorExprSpec,
    ctx: AccessorLoweringContext,
) -> list[Operator]:
    """Expand a syntactic accessor expression into concrete operators."""
    token = spec.token
    operators: list[Operator] = []

    if _try_unwind_constant(operators, spec):
        return operators

    if spec.is_reference and spec.base.is_constant:
        # Probably we must allow reference but mark them as immutable memory locations
        # this was easiest solution at that time
        raise FatalError(
            ReferenceToConstantVariableError(
                name=spec.base.name,
                at=token.location,
            ),
        )

    bound_type, is_aggregate_ref = _lower_expr_into_offset_reference(
        operators,
        ctx,
        spec,
        allow_aggregate_ref=True,
    )
    if is_aggregate_ref:
        if ctx.config.target.architecture != "ARM64":
            raise FatalError(
                CompositeByValueRequiresAArch64Error(at=token.location),
            )
        return operators


    if bound_type.size_in_bytes > 8:
        raise FatalError(
            ExpressionResultExceedsStackCellError(
                type_name=str(bound_type),
                size_in_bytes=bound_type.size_in_bytes,
                at=token.location,
            ),
        )

    return operators


def _resolve_indexable_type(t: Type, token: Token) -> tuple[Type, int, int | None]:
    """Transform indexable type T to underlying type after indexation via offsetting such type by stride.

    Where indexable types is:
        - Arrays, Pointer

    Auto-dereference pointers to arrays such that stride is element size

    :returns: Underlying type, stride, elements count (OOB)
    """
    if isinstance(t, PointerType):
        inner = t.points_to
        if isinstance(inner, ArrayType):
            # *T[N] -> element T, stride sizeof(T)
            return (
                inner.element_type,
                inner.element_type.size_in_bytes,
                inner.elements_count,
            )
        if isinstance(inner, SliceType):
            # *T[N] -> T, stride sizeof(T)
            return (
                inner.element_type,
                inner.element_type.size_in_bytes,
                None,
            )
        # *T -> element T, stride sizeof(T), unsafe OOB
        return inner, inner.size_in_bytes, None
    if isinstance(t, ArrayType):
        # T[N] -> T, stride sizeof(T)
        return (
            t.element_type,
            t.element_type.size_in_bytes,
            t.elements_count,
        )
    if isinstance(t, SliceType):
        # []T -> T, stride sizeof(T)
        return (
            t.element_type,
            t.element_type.size_in_bytes,
            None,
        )

    raise FatalError(NotIndexableError(t, at=token.location))


def _check_compile_time_oob(
    elements_count: int | None,
    index: int,
    at: TokenLocation,
) -> None:
    if (
        elements_count is not None
        and elements_count != 0  # TODO: Also check for unfinished, remove them
        and isinstance(index, int)
        and (index >= elements_count or index < 0)
    ):
        raise FatalError(
            IndexOutOfBoundError(
                index=index,
                bound=elements_count,
                at=at,
            ),
        )


def _lower_index_accessor_expr(
    operators: list[Operator],
    ctx: AccessorLoweringContext,
    bound_type: Type,
    accessor: IndexAccessor,
    token: Token,
) -> Type:
    resolved_type, stride, elements_count = _resolve_indexable_type(bound_type, token)

    if stride == 0:
        raise FatalError(
            IndexWithZeroStrideError(
                t=bound_type,
                underlying_type=resolved_type,
                at=token.location,
            ),
        )

    if isinstance(bound_type, PointerType):
        # Dereference *T, such we will work against target type, not holder
        push_operator(
            operators,
            OperatorType.MEMORY_VARIABLE_READ,
            token,
        )
        bound_type = bound_type.points_to

    if isinstance(bound_type, SliceType):
        push_operator(
            operators,
            OperatorType.STRUCT_FIELD_OFFSET,
            token,
            operand=(bound_type, "data"),
        )
        push_operator(
            operators,
            OperatorType.MEMORY_VARIABLE_READ,
            token,
        )

    index = accessor.index
    if isinstance(index, Variable):
        if not isinstance(index.type, (IntegerType, CharType)):
            raise FatalError(
                NonIntegerIndexError(t=index.type, at=token.location),
            )

        if index.is_constant and isinstance(index.initial_value, int):
            # Fold constant index variable into direct accessor
            index = index.initial_value

    if isinstance(index, int):
        # Access constant by integer (direct int or expanded from constant)

        # TODO(perf): optimize and not push these operators if zero-offset
        _check_compile_time_oob(elements_count, index, token.location)
        push_operator(
            operators,
            OperatorType.PUSH_INTEGER,
            token,
            operand=stride * index,
        )
        push_operator(
            operators,
            OperatorType.ARITHMETIC_PLUS,
            token,
        )
        return resolved_type

    assert isinstance(index, Variable)
    # Access by non-constant variable
    push_operator(
        operators,
        OperatorType.PUSH_INTEGER,
        token,
        operand=stride,
    )
    push_operator(
        operators,
        OperatorType.PUSH_VARIABLE_VALUE,
        token,
        operand=index,
    )
    if ctx.config.runtime.oob_checks and elements_count is not None:
        emit_runtime_hir_oob_check(
            operators,
            token,
            index,
            elements_count,
            ctx,
        )
    push_operator(operators, OperatorType.ARITHMETIC_MULTIPLY, token)
    push_operator(operators, OperatorType.ARITHMETIC_PLUS, token)
    return resolved_type


def _lower_try_derefence_to_aggregate_type(
    operators: list[Operator],
    t: Type,
    token: Token,
) -> Type:
    """Dereference to aggregate type from pointer to it, or skip if already got any aggregate type, suitable for field accessors."""
    if isinstance(t, PointerType):
        if not isinstance(t.points_to, (StructureType, UnionType)):
            raise FatalError(
                FieldAccessOnNonAggregateTypeError(
                    bound_type=t,
                    at=token.location,
                ),
            )

        # If we have struct field accessor for analogue of `->` (E.g *struct)
        # we must dereference that struct pointer and deal with direct pointer to it
        # struct is remapped to pointer holding that type
        # (-auto-deref-)
        push_operator(
            operators,
            OperatorType.MEMORY_VARIABLE_READ,
            token,
        )
        return t.points_to

    if isinstance(t, (StructureType, UnionType)):
        return t

    raise FatalError(
        FieldAccessOnNonAggregateTypeError(
            bound_type=t,
            at=token.location,
        ),
    )


def _lower_field_accessor_expr(
    operators: list[Operator],
    bound_type: Type,
    accessor: FieldAccessor,
    token: Token,
) -> Type:
    bound_type = _lower_try_derefence_to_aggregate_type(operators, bound_type, token)

    assert isinstance(bound_type, (StructureType, UnionType))
    if isinstance(bound_type, StructureType):
        if not bound_type.has_field(accessor.field):
            raise FatalError(
                UnknownFieldAccessorError(
                    field=accessor.field,
                    at=token.location,
                    aggregate=bound_type,
                ),
            )

        push_operator(
            operators,
            OperatorType.STRUCT_FIELD_OFFSET,
            token,
            operand=(bound_type, accessor.field),
        )
        return bound_type.get_field_type(accessor.field)
    if isinstance(bound_type, UnionType):
        if not bound_type.has_member(accessor.field):
            raise FatalError(
                UnknownFieldAccessorError(
                    field=accessor.field,
                    at=token.location,
                    aggregate=bound_type,
                ),
            )

        # As it is union any field is same as field itself, so we just typecast for typechecker to know that we are dereference/lowered it
        member_type = bound_type.get_member_type(accessor.field)
        push_operator(
            operators,
            OperatorType.STATIC_TYPE_CAST,
            token,
            operand=PointerType(member_type),
        )
        return member_type
    assert_never(bound_type)


def _is_large_aggregate(t: Type) -> bool:
    """Is this type an aggregate eligible for by-value invisible-reference passing.

    The threshold is the AARCH64 (AAPCS64) composite boundary: structs/unions larger
    than 16 bytes travel by invisible reference (pointer), matching the C ABI used by
    extern functions. Smaller composites (9..16B, e.g. a `Vector3` mirror) would need
    register-splitting marshalling instead and are deliberately rejected for now.
    """
    return t.size_in_bytes > 16 and isinstance(t, (StructureType, UnionType))


def _lower_expr_into_offset_reference(
    operators: list[Operator],
    ctx: AccessorLoweringContext,
    spec: AccessorExprSpec,
    *,
    allow_aggregate_ref: bool = False,
) -> tuple[Type, bool]:
    """Lower expression into operators.

    :returns: Tuple of (result type, is-aggregate-reference). With `allow_aggregate_ref`,
        a large aggregate result is spilled as a pointer to the object (marked with
        `AggregateRefType` inside the emitted address operator's `tc_meta`) instead of
        being loaded onto a stack cell — the invisible-reference calling convention.
    """
    token = spec.token

    if spec.is_direct_expr():
        # var x; x;
        if allow_aggregate_ref and _is_large_aggregate(spec.base.type):
            push_operator(
                operators,
                OperatorType.PUSH_VARIABLE_ADDRESS,
                token,
                spec.base,
            )
            operators[0].tc_meta = AggregateRefType(
                points_to=spec.base.type,
            )
            return spec.base.type, True

        push_operator(
            operators,
            OperatorType.PUSH_VARIABLE_VALUE,
            token,
            spec.base,
        )
        return spec.base.type, False

    push_operator(
        operators,
        OperatorType.PUSH_VARIABLE_ADDRESS,
        token,
        spec.base,
    )

    bound_type = spec.base.type  # Assume PointerType under the hood

    for accessor in spec.chain:
        match accessor:
            case IndexAccessor():
                bound_type = _lower_index_accessor_expr(
                    operators,
                    ctx,
                    bound_type,
                    accessor,
                    token,
                )
            case FieldAccessor():
                bound_type = _lower_field_accessor_expr(
                    operators,
                    bound_type,
                    accessor,
                    token,
                )
            case _:
                assert_never(accessor)

    if not spec.is_reference:
        if allow_aggregate_ref and _is_large_aggregate(bound_type):
            # Keep the computed address (base plus accessor chain offsets) as an
            # aggregate standing in for its value on the operand stack
            operators[0].tc_meta = AggregateRefType(points_to=bound_type)
            return bound_type, True

        push_operator(
            operators,
            OperatorType.MEMORY_VARIABLE_READ,
            token,
        )
        return bound_type, False

    return PointerType(bound_type), False


def _try_unwind_constant(
    operators: list[Operator],
    spec: AccessorExprSpec,
) -> bool:
    if not spec.base.is_constant:
        return False

    if not spec.is_direct_expr():
        return False  # Chain, cant unwind

    assert spec.base.initial_value is not None, (
        spec.base.defined_at,
        spec.token.location,
    )

    if isinstance(spec.base.initial_value, IntegerLiteral):
        if spec.base.size_in_bytes != 8:
            return False
        push_operator(
            operators,
            OperatorType.PUSH_INTEGER,
            spec.token,
            operand=spec.base.initial_value.value,
        )

        return True

    return False
