from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, assert_never

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.hir.operator import (
    FunctionCallOperand,
    OperatorType,
    TypecastMeta,
)
from libgofra.hir.variable import Variable, VariableStorageClass
from libgofra.parser.errors.user_defined_compile_time_error import (
    UserDefinedCompileTimeError,
)
from libgofra.parser.errors.variable_with_void_type import (
    VariableCannotHasVoidTypeParserError,
)
from libgofra.typecheck.casts import resolve_type_cast_to_kind
from libgofra.typecheck.errors.aggregate_value_not_storable import (
    AggregateValueNotStorableError,
)
from libgofra.typecheck.errors.cannot_cast_to_given_type import (
    CannotCastToGivenTypeError,
)
from libgofra.typecheck.errors.read_only_memory_assignment import (
    ReadOnlyMemoryAssignmentError,
)
from libgofra.typecheck.errors.return_value_missing import (
    ReturnValueMissingTypecheckError,
)
from libgofra.typecheck.literals import validate_variable_initializer
from libgofra.typecheck.static_linter import (
    emit_no_return_attribute_propagation_warning,
    emit_unreachable_code_after_early_return_warning,
    emit_unreachable_code_after_no_return_call_warning,
    lint_stack_memory_retval,
)
from libgofra.types import Type
from libgofra.types.comparison import is_types_same, is_typestack_same
from libgofra.types.composite.array import ArrayType
from libgofra.types.composite.function import FunctionType
from libgofra.types.composite.pointer import (
    AggregateRefType,
    PointerMemoryLocation,
    PointerType,
)
from libgofra.types.composite.string import StringType
from libgofra.types.composite.structure import StructureType
from libgofra.types.primitive.boolean import BoolType
from libgofra.types.primitive.character import CharType
from libgofra.types.primitive.enums import EnumType
from libgofra.types.primitive.floats import F32Type, F64Type
from libgofra.types.primitive.integers import I64Type, IntegerType
from libgofra.types.primitive.void import VoidType

from ._scope import TypecheckScope
from .exceptions import (
    TypecheckBlockStackMismatchError,
    TypecheckFunctionTypeContractOutViolatedError,
    TypecheckInvalidBinaryMathArithmeticsError,
    TypecheckInvalidPointerArithmeticsError,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from libgofra.hir.function import Function
    from libgofra.hir.module import Module
    from libgofra.hir.operator import Operator
    from libgofra.lexer.tokens import TokenLocation

# TODO!!!(@kirillzhosul): Typechecker may skip typechecking if early-return is occurred  # noqa: TD004

# TODO(@kirillzhosul): Probably be something like an debug flag
# Traces each operation on stack to search bugs in typechecker
DEBUG_TRACE_TYPESTACK = False


@dataclass
class EmulatedTypeBlock:
    types: Sequence[Type]
    reason: Literal[
        "end-of-block",  # Reached its end when has no more operators
        "early-return",  # Hit `return` (not for end-of-block)
        "no-return-func-call",  # Called to a function which is defined as no return - imply that cannot really execute anything after that
    ]


@dataclass(frozen=True, slots=True)
class VariableHasZeroSizeTypeError(DiagnosticSpec):
    code = "variable-has-zero-size-type"

    name: str
    type_name: str
    at: TokenLocation

    def message(self) -> str:
        return f"variable '{self.name}' has type '{self.type_name}', which has zero byte size"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "variable defined here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "zero-sized variable types are prohibited (possible alternative to void)",
        )

    def help(self) -> str | None:
        return "use a variable type with non-zero size"


@dataclass(frozen=True, slots=True)
class NoReturnFunctionHasReturnValueError(DiagnosticSpec):
    code = "no-return-function-has-return-value"

    name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"function '{self.name}' has the 'no-return' attribute "
            f"but has a return value"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "function defined here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("functions marked 'no-return' must not return a value",)

    def help(self) -> str | None:
        return "remove the 'no-return' attribute, or remove the return value"


@dataclass(frozen=True, slots=True)
class ElseOperatorReachedTypecheckerError(DiagnosticSpec):
    code = "else-operator-reached-typechecker"

    at: TokenLocation

    def message(self) -> str:
        return "'else' operator reached the typechecker unexpectedly"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'else' operator here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "the typechecker must emulate 'else' blocks before reaching this operator",
        )

    def help(self) -> str | None:
        return None


@dataclass(frozen=True, slots=True)
class MemoryWriteIntoTemporaryError(DiagnosticSpec):
    code = "memory-write-into-non-pointer"

    value_type_name: str
    holder_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"cannot write '{self.value_type_name}' into "
            f"'{self.holder_type_name}': the target is not a pointer"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "memory write here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("memory write expects a pointer on the left side of the stack",)

    def help(self) -> str | None:
        return "push a pointer before writing through it"


@dataclass(frozen=True, slots=True)
class WriteStoreTypeMismatchError(DiagnosticSpec):
    code = "write-store-type-mismatch"

    holder_type_name: str
    value_type_name: str
    store_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"storage and value type mismatch: storing '{self.store_type_name}' "
            f"into a '{self.value_type_name}' location"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "store here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            f"holder type: {self.holder_type_name}",
            f"expected value type: {self.value_type_name}",
            f"actual value type: {self.store_type_name}",
        )

    def help(self) -> str | None:
        return "cast the value to the location's type before storing"


@dataclass(frozen=True, slots=True)
class CannotStoreTypeOfSizeError(DiagnosticSpec):
    code = "cannot-store-type-of-size"

    type_name: str
    size_in_bytes: int
    at: TokenLocation

    def message(self) -> str:
        return (
            f"cannot store type '{self.type_name}' of size {self.size_in_bytes} bytes"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "store here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("only 1, 2, 4, and 8 byte values can be stored",)

    def help(self) -> str | None:
        return "store a value of a supported size"


@dataclass(frozen=True, slots=True)
class DereferenceNonPointerTypeError(DiagnosticSpec):
    code = "dereference-non-pointer-type"

    type_name: str
    at: TokenLocation

    def message(self) -> str:
        return f"cannot dereference non-pointer type '{self.type_name}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "dereference here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("memory load expects a pointer on the stack",)

    def help(self) -> str | None:
        return "push a pointer before dereferencing it"


@dataclass(frozen=True, slots=True)
class CannotLoadTypeOfSizeError(DiagnosticSpec):
    code = "cannot-load-type-of-size"

    type_name: str
    size_in_bytes: int
    at: TokenLocation

    def message(self) -> str:
        return f"cannot load type '{self.type_name}' of size {self.size_in_bytes} bytes"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "load here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("only 1, 2, 4, and 8 byte values can be loaded",)

    def help(self) -> str | None:
        return "load a value of a supported size"


@dataclass(frozen=True, slots=True)
class UnknownStructureFieldError(DiagnosticSpec):
    code = "unknown-structure-field"

    field: str
    structure_name: str
    at: TokenLocation

    def message(self) -> str:
        return f"unknown field '{self.field}' for structure '{self.structure_name}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"field '{self.field}' used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (f"structure: {self.structure_name}",)

    def help(self) -> str | None:
        return "check the field name, or declare it in the structure"


@dataclass(frozen=True, slots=True)
class AmbiguousStackSizeAtFunctionEndError(DiagnosticSpec):
    code = "ambiguous-stack-size-at-function-end"

    function_name: str
    stack_size: int
    at: TokenLocation

    def message(self) -> str:
        return (
            f"ambiguous stack size at the end of function '{self.function_name}' "
            f"(size {self.stack_size})"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "function defined here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("at most one value may be left on the stack at the function end",)

    def help(self) -> str | None:
        return "drop extra values from the stack before returning"


def on_lint_warning_suppressed(_: str) -> None:
    return None


def validate_type_safety(
    module: Module,
    *,
    on_lint_warning: Callable[[str], None] | None,
) -> None:
    """Validate type safety of an program by type checking all given functions."""
    if on_lint_warning is None:
        on_lint_warning = on_lint_warning_suppressed

    for function in module.functions.values():
        if function.attrs.external:
            # Skip symbols that are has no compile-time known executable operators as have nothing to typecheck
            continue

        validate_function_type_safety(
            function=function,
            module=module,
            on_lint_warning=on_lint_warning,
        )

    _typecheck_variables_stage(module)


def validate_variable(variable: Variable[Type]) -> None:
    var_t = variable.type
    if isinstance(var_t, VoidType):
        raise FatalError(
            VariableCannotHasVoidTypeParserError(
                varname=variable.name,
                defined_at=variable.defined_at,
            ),
        )

    if var_t and var_t.size_in_bytes == 0:
        raise FatalError(
            VariableHasZeroSizeTypeError(
                name=variable.name,
                type_name=str(var_t),
                at=variable.defined_at,
            ),
        )


def _typecheck_variables_stage(
    module: Module,
) -> None:
    for variable in module.variables.values():
        validate_variable_initializer(variable, module)
        validate_variable(variable)

    for function in module.functions.values():
        for variable in function.variables.values():
            validate_variable_initializer(variable, module)
            validate_variable(variable)


def validate_function_type_safety(
    function: Function,
    module: Module,
    *,
    on_lint_warning: Callable[[str], None],
) -> EmulatedTypeBlock:
    """Emulate and validate function type safety inside."""
    func_block = emulate_type_stack_for_operators(
        operators=function.operators,
        module=module,
        initial_type_stack=function.parameter_types,
        on_lint_warning=on_lint_warning,
        current_function=function,
    )

    # TODO(@kirillzhosul): Probably this should be refactored due to overall new complexity of an `ANY` and coercion.

    if func_block.reason == "no-return-func-call" and not function.attrs.no_return:
        emit_no_return_attribute_propagation_warning(on_lint_warning, function)

    if function.attrs.no_return and function.has_return_value():
        raise FatalError(
            NoReturnFunctionHasReturnValueError(
                name=function.name,
                at=function.defined_at,
            ),
        )

    if not function.has_return_value() and func_block.types:
        # function must not return any
        raise FatalError(
            TypecheckFunctionTypeContractOutViolatedError(
                function=function,
                type_stack=list(func_block.types),
            ),
        )

    if function.attrs.naked:
        return func_block

    _validate_retval_stack(function, func_block.types, return_hit_at=None)
    if function.has_return_value():  # and reason != "no-return-func-call":
        retval_t = func_block.types[0]
        lint_stack_memory_retval(on_lint_warning, function, retval_t)

    return func_block


def emulate_type_stack_for_operators(  # noqa: PLR0913, PLR0917
    operators: Sequence[Operator],
    module: Module,
    initial_type_stack: Sequence[Type],
    current_function: Function,
    on_lint_warning: Callable[[str], None],
    blocks_idx_shift: int = 0,
) -> EmulatedTypeBlock:
    """Emulate and return resulting type stack from given operators.

    Functions are provided so calling it will dereference new emulation type stack.
    """
    scope = TypecheckScope(types=list(initial_type_stack))

    idx_max, idx = len(operators), 0
    while idx < idx_max:
        operator, idx = operators[idx], idx + 1
        if DEBUG_TRACE_TYPESTACK:
            print(operator.location, scope.types, operator.type)
        match operator.type:
            case (
                OperatorType.CONDITIONAL_WHILE
                | OperatorType.CONDITIONAL_FOR
                | OperatorType.CONDITIONAL_END
            ):
                # These operators does not perform any *real* operations
                # they just mark conditional block start
                pass
            case OperatorType.CONDITIONAL_DO | OperatorType.CONDITIONAL_IF:
                # Treat integer also as *comparable*
                scope.raise_for_operator_arguments(operator, (BoolType,))

                # Acquire where this block jumps, shift due to emulation layers
                assert operator.jumps_to_operator_idx
                jumps_to_idx = operator.jumps_to_operator_idx - blocks_idx_shift
                assert operators[jumps_to_idx].type in (
                    OperatorType.CONDITIONAL_END,
                    OperatorType.CONDITIONAL_ELSE,
                )

                block = emulate_type_stack_for_operators(
                    operators=operators[idx:jumps_to_idx],
                    module=module,
                    initial_type_stack=scope.types[::],
                    blocks_idx_shift=blocks_idx_shift + idx,
                    current_function=current_function,
                    on_lint_warning=on_lint_warning,
                )

                if block.reason not in (
                    "early-return",
                    "no-return-func-call",
                ) and not is_typestack_same(
                    block.types,
                    scope.types,
                ):
                    # If block reached its end it must not modify stack
                    raise FatalError(
                        TypecheckBlockStackMismatchError(
                            operator_begin=operator,
                            operator_end=operators[jumps_to_idx],
                            stack_before_block=scope.types,
                            stack_after_block=block.types,
                        ),
                    )

                if operators[jumps_to_idx].type == OperatorType.CONDITIONAL_ELSE:
                    else_op = operators[jumps_to_idx]

                    assert else_op.jumps_to_operator_idx is not None
                    end_idx = else_op.jumps_to_operator_idx - blocks_idx_shift
                    assert operators[end_idx].type == OperatorType.CONDITIONAL_END

                    else_block = emulate_type_stack_for_operators(
                        operators=operators[jumps_to_idx + 1 : end_idx],
                        module=module,
                        initial_type_stack=scope.types[::],
                        blocks_idx_shift=blocks_idx_shift + jumps_to_idx + 1,
                        current_function=current_function,
                        on_lint_warning=on_lint_warning,
                    )

                    if else_block.reason not in (
                        "early-return",
                        "no-return-func-call",
                    ) and not is_typestack_same(
                        else_block.types,
                        scope.types,
                    ):
                        raise FatalError(
                            TypecheckBlockStackMismatchError(
                                operator_begin=else_op,
                                operator_end=operators[end_idx],
                                stack_before_block=scope.types,
                                stack_after_block=else_block.types,
                            ),
                        )

                    idx = end_idx
                else:
                    # Skip this part as we typecheck below and acquire type stack
                    idx = jumps_to_idx
            case _:
                etb = _emulate_scope_unconditional_hir_operator(
                    operators,
                    current_function,
                    module,
                    operator,
                    scope,
                    idx,
                    on_lint_warning,
                    is_sub_scope=blocks_idx_shift == 0,
                )
                if etb:
                    return etb

    return EmulatedTypeBlock(
        scope.types,
        reason="end-of-block",
    )


def _emulate_scope_unconditional_hir_operator(  # noqa: PLR0913, PLR0917
    operators: Sequence[Operator],
    current_function: Function,
    module: Module,
    operator: Operator,
    scope: TypecheckScope,
    idx: int,
    on_lint_warning: Callable[[str], None],
    *,
    is_sub_scope: bool,
) -> EmulatedTypeBlock | None:
    match operator.type:
        case OperatorType.INLINE_RAW_ASM:
            # Assembly cannot be typechecked
            # unless we introduce more powerful constructions of inlining assembly
            # (potentially this allows typechecking)
            ...
        case OperatorType.COMPILE_TIME_ERROR:
            # Raise an error if this code is reachable at type checking stage
            # possibly, this can be not a part of typechecker
            # but currently only typechecker validates any sort of DCE
            assert isinstance(operator.operand, str)
            raise FatalError(
                UserDefinedCompileTimeError(
                    message_text=operator.operand,
                    at=operator.token.location,
                ),
            )
        case (
            OperatorType.CONDITIONAL_WHILE
            | OperatorType.CONDITIONAL_FOR
            | OperatorType.CONDITIONAL_END
        ):
            ...  # Nothing here as there nothing to typecheck
        case OperatorType.CONDITIONAL_ELSE:
            raise FatalError(
                ElseOperatorReachedTypecheckerError(at=operator.location),
            )
        case OperatorType.DEBUGGER_BREAKPOINT:
            ...
        case OperatorType.CONDITIONAL_DO | OperatorType.CONDITIONAL_IF:
            raise AssertionError
        case OperatorType.PUSH_STRING:
            assert isinstance(operator.operand, str)
            scope.push_types(
                PointerType(
                    points_to=StringType(),
                    memory_location=PointerMemoryLocation.STATIC,
                ),
            )
        case OperatorType.PUSH_VARIABLE_ADDRESS:
            assert isinstance(operator.operand, Variable)
            variable = operator.operand

            memory_location = {
                VariableStorageClass.STACK: PointerMemoryLocation.STACK,
                VariableStorageClass.STATIC: PointerMemoryLocation.STATIC,
            }[variable.storage_class]

            t = variable.type
            if isinstance(operator.tc_meta, AggregateRefType):
                # Invisible reference: stack holds the address of an aggregate
                # standing in for its value in call-argument position
                scope.push_types(
                    AggregateRefType(points_to=t, memory_location=memory_location),
                )
            else:
                ptr = PointerType(
                    points_to=t,
                    memory_location=memory_location,
                )
                scope.push_types(ptr)
        case OperatorType.PUSH_INTEGER:
            scope.push_types(I64Type())
        case OperatorType.PUSH_FLOAT:
            scope.push_types(F64Type())
        case OperatorType.FUNCTION_RETURN:
            type_block = EmulatedTypeBlock(
                scope.types,
                reason="early-return",
            )
            if operators[idx:]:
                emit_unreachable_code_after_early_return_warning(
                    on_lint_warning,
                    current_function,
                    return_at=operator.location,
                    unreachable_at=operators[idx].location,
                )

            _validate_retval_stack(
                current_function,
                scope.types,
                return_hit_at=operator.location,
            )
            return type_block
        case OperatorType.FUNCTION_CALL:
            assert isinstance(operator.operand, FunctionCallOperand)

            operand = operator.operand
            function = module.resolve_function_dependency(
                operand.module,
                operand.get_name(),
            )

            if function is None:
                return None  # TODO(@kirillzhosul): Refactor with tolerant mode
            if function.parameters:
                scope.raise_for_function_arguments(
                    callee=function,
                    caller=current_function,
                    at=operator,
                )

                # TODO(@kirillzhosul): Pointers are for now not type-checked at function call level
                # so passing an *int to *char[] function is valid as they both are an pointer

            if function == current_function and is_sub_scope:
                on_lint_warning(
                    f"Function '{current_function.name}' cannot return without recursion. This will lead to infinite recursion loop. Recursive call at {operator.location}",
                )

            if function.attrs.no_return:  # noqa: SIM102
                if operators[idx:]:
                    emit_unreachable_code_after_no_return_call_warning(
                        on_lint_warning,
                        call_from=current_function,
                        call_at=operator.location,
                        unreachable_at=operators[idx].location,
                        callee=function,
                    )

                # Previously, there was short-circuit
                # but after some changes - we cannot ensure
                # that underlying stages will receive fully type checked HIR
                # so we still continue type checking these blocks
                #
                # return EmulatedTypeBlock(
                #    scope.types,
                #    reason="no-return-func-call",# noqa: ERA001
                # )# noqa: ERA001
            if function.has_return_value():
                scope.push_types(function.return_type)

        case OperatorType.ARITHMETIC_MODULUS:
            # Math arithmetics operates only on integers
            # so no pointers/booleans/etc are allowed inside these intrinsics

            scope.raise_for_enough_arguments(
                operator,
                required_args=2,
            )
            b, a = (
                scope.pop_type_from_stack(),
                scope.pop_type_from_stack(),
            )

            a_coerces = isinstance(a, IntegerType)
            b_coerces = isinstance(b, IntegerType)

            if not a_coerces or not b_coerces:
                raise FatalError(
                    TypecheckInvalidBinaryMathArithmeticsError(
                        actual_lhs_type=a,
                        actual_rhs_type=b,
                        operator=operator,
                    ),
                )

            operator.tc_meta = I64Type()
            scope.push_types(I64Type())
        case OperatorType.ARITHMETIC_MULTIPLY | OperatorType.ARITHMETIC_DIVIDE:
            scope.raise_for_enough_arguments(
                operator,
                required_args=2,
            )
            b, a = (
                scope.pop_type_from_stack(),
                scope.pop_type_from_stack(),
            )

            if isinstance(a, F64Type) and isinstance(b, F64Type):
                operator.tc_meta = F64Type()
                scope.push_types(F64Type())
            elif isinstance(a, F32Type) and isinstance(b, F32Type):
                operator.tc_meta = F32Type()
                scope.push_types(F32Type())
            elif isinstance(a, IntegerType) and isinstance(b, IntegerType):
                operator.tc_meta = I64Type()
                scope.push_types(I64Type())
            else:
                raise FatalError(
                    TypecheckInvalidBinaryMathArithmeticsError(
                        actual_lhs_type=a,
                        actual_rhs_type=b,
                        operator=operator,
                    ),
                )
        case OperatorType.ARITHMETIC_MINUS | OperatorType.ARITHMETIC_PLUS:
            scope.raise_for_enough_arguments(
                operator,
                required_args=2,
            )

            b, a = (
                scope.pop_type_from_stack(),
                scope.pop_type_from_stack(),
            )

            def _resolve_pointer_arithmetics(a: Type, b: Type) -> Type | None:
                if isinstance(b, PointerType):
                    b, a = a, b  # commutative PA

                assert isinstance(a, PointerType)
                if not isinstance(b, IntegerType):
                    return None

                if isinstance(a.points_to, ArrayType):
                    return PointerType(
                        points_to=a.points_to.element_type,
                        memory_location=a.memory_location,
                    )

                if a.points_to.size_in_bytes == 0:
                    return None  # *void + int

                return a

            if isinstance(a, PointerType) or isinstance(b, PointerType):
                new_type = _resolve_pointer_arithmetics(a, b)
                if new_type:
                    return scope.push_types(new_type)
                raise FatalError(
                    TypecheckInvalidPointerArithmeticsError(
                        actual_lhs_type=a,
                        actual_rhs_type=b,
                        operator=operator,
                    ),
                )

            if isinstance(a, F64Type) and isinstance(b, F64Type):
                operator.tc_meta = F64Type()
                scope.push_types(F64Type())
                return None
            if isinstance(a, F32Type) and isinstance(b, F32Type):
                operator.tc_meta = F32Type()
                scope.push_types(F32Type())
                return None

            # Integer math
            scope.push_types(b, a)
            scope.raise_for_operator_arguments(
                operator,
                (IntegerType,),
                (IntegerType,),
            )
            operator.tc_meta = I64Type()
            scope.push_types(I64Type())

        case OperatorType.MEMORY_VARIABLE_WRITE:
            mut_scope = scope.types[:2:]
            scope.raise_for_operator_arguments(
                operator,
                (PointerType,),
                (
                    I64Type,
                    PointerType,
                    BoolType,
                    CharType,
                    FunctionType,
                    EnumType,
                    F64Type,
                    F32Type,
                ),
            )
            value_holder_type = mut_scope[-2]
            store_type = mut_scope[-1]
            if not isinstance(value_holder_type, PointerType):
                raise FatalError(
                    MemoryWriteIntoTemporaryError(
                        value_type_name=str(store_type),
                        holder_type_name=str(value_holder_type),
                        at=operator.location,
                    ),
                )
            if value_holder_type.is_read_only_memory:
                raise FatalError(
                    ReadOnlyMemoryAssignmentError(at=operator.location),
                )

            if isinstance(store_type, AggregateRefType):
                # Aggregates travel as addresses (invisible reference), never as raw
                # cell-sized values — refuse silently-corrupting scalar stores
                raise FatalError(
                    AggregateValueNotStorableError(at=operator.location),
                )

            value_type = value_holder_type.points_to
            base_type_is_same = type(value_type) == type(store_type)  # noqa: E721
            if base_type_is_same and not is_types_same(
                value_type,
                store_type,
                strategy="strict-same-type",
            ):
                raise FatalError(
                    WriteStoreTypeMismatchError(
                        holder_type_name=str(value_holder_type),
                        value_type_name=str(value_type),
                        store_type_name=str(store_type),
                        at=operator.location,
                    ),
                )

            if store_type.size_in_bytes not in (1, 2, 4, 8):
                raise FatalError(
                    CannotStoreTypeOfSizeError(
                        type_name=str(store_type),
                        size_in_bytes=store_type.size_in_bytes,
                        at=operator.location,
                    ),
                )
            operator.tc_meta = store_type
        case OperatorType.LOAD_PARAM_ARGUMENT:
            scope.raise_for_enough_arguments(operator, required_args=1)
            scope.consume_n_arguments(1)
        case OperatorType.MEMORY_VARIABLE_READ:
            scope.raise_for_enough_arguments(operator, 1)
            ptr_t = scope.pop_type_from_stack()
            if not isinstance(ptr_t, PointerType):
                raise FatalError(
                    DereferenceNonPointerTypeError(
                        type_name=str(ptr_t),
                        at=operator.location,
                    ),
                )

            revealed_type = ptr_t.points_to
            if isinstance(revealed_type, ArrayType):
                revealed_type = revealed_type.element_type
            if revealed_type.size_in_bytes not in (1, 2, 4, 8):
                raise FatalError(
                    CannotLoadTypeOfSizeError(
                        type_name=str(revealed_type),
                        size_in_bytes=revealed_type.size_in_bytes,
                        at=operator.location,
                    ),
                )

            operator.tc_meta = revealed_type
            scope.push_types(revealed_type)
        case OperatorType.PUSH_VARIABLE_VALUE:
            # TODO(@kirillzhosul): Should be refactored as consist of PUSH_VARIABLE_ADDRESS + MEMORY_VARIABLE_READ
            assert isinstance(operator.operand, Variable), operator.operand
            variable = operator.operand

            memory_location = {
                VariableStorageClass.STACK: PointerMemoryLocation.STACK,
                VariableStorageClass.STATIC: PointerMemoryLocation.STATIC,
            }[variable.storage_class]

            revealed_type = variable.type
            if isinstance(revealed_type, ArrayType):
                revealed_type = revealed_type.element_type

            operator.tc_meta = revealed_type
            scope.push_types(revealed_type)
        case OperatorType.STACK_COPY:
            scope.raise_for_enough_arguments(operator, required_args=1)
            argument_type = scope.pop_type_from_stack()
            scope.push_types(argument_type, argument_type)
        case OperatorType.COMPARE_EQUALS | OperatorType.COMPARE_NOT_EQUALS:
            scope.raise_for_enough_arguments(operator, required_args=2)
            b = scope.types[-1]
            a = scope.types[-2]
            operator.tc_meta = (
                F64Type()
                if (isinstance(a, F64Type) and isinstance(b, F64Type))
                else I64Type()
            )
            scope.raise_for_operator_arguments(
                operator,
                (IntegerType, BoolType, F64Type, F32Type),
                (IntegerType, BoolType, F64Type, F32Type),
            )
            scope.push_types(BoolType())
        case (
            OperatorType.COMPARE_LESS_EQUALS
            | OperatorType.COMPARE_LESS
            | OperatorType.COMPARE_GREATER_EQUALS
            | OperatorType.COMPARE_GREATER
        ):
            scope.raise_for_enough_arguments(operator, required_args=2)
            b = scope.types[-1]
            a = scope.types[-2]
            operator.tc_meta = (
                F64Type()
                if (isinstance(a, F64Type) and isinstance(b, F64Type))
                else I64Type()
            )
            scope.raise_for_operator_arguments(
                operator,
                (IntegerType, F64Type, F32Type),
                (IntegerType, F64Type, F32Type),
            )
            scope.push_types(BoolType())
        case OperatorType.STACK_DROP:
            scope.raise_for_enough_arguments(operator, 1)
            scope.consume_n_arguments(1)
        case OperatorType.SYSCALL:
            args_count = operator.operand
            assert isinstance(args_count, int)

            argument_types = (
                (
                    IntegerType,
                    PointerType,
                )
                for _ in range(args_count + 1)
            )
            scope.raise_for_operator_arguments(
                operator,
                *argument_types,
            )
            scope.push_types(I64Type())
        case OperatorType.STACK_SWAP:
            scope.raise_for_enough_arguments(operator, required_args=2)
            b, a = (
                scope.pop_type_from_stack(),
                scope.pop_type_from_stack(),
            )
            scope.push_types(b, a)

        case OperatorType.LOGICAL_OR | OperatorType.LOGICAL_AND:
            scope.raise_for_operator_arguments(
                operator,
                (BoolType,),
                (BoolType,),
            )
            scope.push_types(BoolType())
        case OperatorType.LOGICAL_NOT:
            scope.raise_for_operator_arguments(operator, (BoolType,))
            scope.push_types(BoolType())
        case (
            OperatorType.BITWISE_OR
            | OperatorType.BITWISE_AND
            | OperatorType.SHIFT_LEFT
            | OperatorType.SHIFT_RIGHT
            | OperatorType.BITWISE_XOR
        ):
            scope.raise_for_operator_arguments(
                operator,
                (IntegerType,),
                (IntegerType,),
            )
            operator.tc_meta = I64Type()
            scope.push_types(I64Type())

        case OperatorType.STATIC_TYPE_CAST:
            assert isinstance(operator.operand, Type)
            scope.raise_for_enough_arguments(operator, required_args=1)

            to_type_cast = operator.operand
            previous_type = scope.pop_type_from_stack()

            kind = resolve_type_cast_to_kind(source=previous_type, target=to_type_cast)
            if kind is None:
                raise FatalError(
                    CannotCastToGivenTypeError(
                        source=previous_type,
                        target=to_type_cast,
                        at=operator.location,
                    ),
                )

            operator.tc_meta = TypecastMeta(
                a=previous_type,
                b=to_type_cast,
                kind=kind,
            )

            scope.push_types(to_type_cast)
        case OperatorType.STRUCT_FIELD_OFFSET:
            scope.raise_for_enough_arguments(operator, required_args=1)
            struct_pointer_type = scope.pop_type_from_stack()
            assert isinstance(struct_pointer_type, PointerType), (
                f"Expected STRUCT_FIELD_OFFSET to have structure pointer type on type stack but got {struct_pointer_type}"
            )

            struct_type = struct_pointer_type.points_to
            assert isinstance(operator.operand, tuple)
            _, struct_field = (
                operator.operand
            )  # TODO(@kirillzhosul): Checkout same struct
            assert isinstance(struct_field, str), (
                "Expected struct field as an string in operand"
            )
            assert isinstance(struct_type, StructureType), (
                f"Expected STRUCT_FIELD_OFFSET to have structure type on type stack but got {struct_type}"
            )

            if struct_field not in struct_type.natural_fields:
                raise FatalError(
                    UnknownStructureFieldError(
                        field=struct_field,
                        structure_name=struct_type.name,
                        at=operator.location,
                    ),
                )

            field_type = struct_type.get_field_type(struct_field)
            if isinstance(struct_pointer_type, AggregateRefType):
                # Invisible reference: accessor chain keeps standing in for
                # the (new) aggregate value on the operand stack — preserve the class
                scope.push_types(
                    AggregateRefType(
                        points_to=field_type,
                        memory_location=struct_pointer_type.memory_location,
                    ),
                )
            else:
                scope.push_types(
                    PointerType(
                        points_to=field_type,
                        memory_location=struct_pointer_type.memory_location,
                    ),
                )

        case OperatorType.FUNCTION_CALL_FROM_STACK_POINTER:
            scope.raise_for_enough_arguments(operator, required_args=1)
            function_t = scope.pop_type_from_stack()
            assert isinstance(function_t, FunctionType)
            scope.raise_for_function_arguments(
                callee=function_t,
                caller=current_function,
                at=operator,
            )
            if not isinstance(function_t.return_type, VoidType):
                scope.push_types(function_t.return_type)
        case OperatorType.PUSH_FUNCTION_POINTER:
            assert isinstance(operator.operand, FunctionCallOperand)
            operand = operator.operand
            function = module.resolve_function_dependency(
                operand.module,
                operand.get_name(),
            )

            assert function is not None, (
                "Function existence must be resolved before typechecker stage!"
            )
            scope.push_types(FunctionType.from_hir(function))
        case _:
            assert_never(operator.type)

    return None


def _validate_retval_stack(
    function: Function,
    emulated_type_stack: Sequence[Type],
    return_hit_at: TokenLocation | None,
) -> None:
    _ = return_hit_at  # TODO(@kirillzhosul): Emit an proper warning
    if len(emulated_type_stack) > 1:
        raise FatalError(
            AmbiguousStackSizeAtFunctionEndError(
                function_name=function.name,
                stack_size=len(emulated_type_stack),
                at=function.defined_at,
            ),
        )
    if not function.has_return_value():
        return
    if len(emulated_type_stack) == 0:
        raise FatalError(
            ReturnValueMissingTypecheckError(owner=function),
        )

    retval_t = emulated_type_stack[0]
    if not is_types_same(
        a=retval_t,
        b=function.return_type,
        strategy="strict-same-type",
    ):
        # type mismatch.
        raise FatalError(
            TypecheckFunctionTypeContractOutViolatedError(
                function=function,
                type_stack=list(emulated_type_stack),
            ),
        )
