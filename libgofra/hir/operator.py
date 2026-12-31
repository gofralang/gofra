from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING

from libgofra.hir.variable import Variable
from libgofra.lexer.tokens import Token, TokenLocation
from libgofra.types._base import Type
from libgofra.types.composite.structure import StructureType

if TYPE_CHECKING:
    from libgofra.hir.function import Function


class OperatorType(Enum):
    """HIR type of an operator.

    HIR operator types is flat and contains all possible operations / instructions.
    """

    # Push arbitrary number (integer of arbitrary byte size) onto stack
    # it is up to the next layers (e.g codegen) to infer that size with corresponding storage
    # any type which is scalar/arithmetical is treated as an integer (e.g bool)
    PUSH_INTEGER = auto()
    PUSH_FLOAT = auto()
    PUSH_FUNCTION_POINTER = auto()

    # Push address of static string onto stack (structure type definition)
    # TODO(@kirillzhosul): Review C-Strings - https://github.com/gofralang/gofra/issues/27
    PUSH_STRING = auto()

    # Push address of variable (local or global one, storage class is not specified)
    PUSH_VARIABLE_ADDRESS = auto()

    # Direct inline string of assembly syntax for codegen
    # Does not specify clobbered registries and memory
    # just direct pasting of assembly
    INLINE_RAW_ASM = auto()

    # Syntactic placeholder of a variable accessor chain (e.g `x.field[0].y`),
    # emitted by the parser without resolving any types. The resolve pass
    # (`libgofra.resolve`) expands it into concrete address-arithmetic operators
    ACCESSOR_EXPR = auto()

    # If this operator is reachable (as far as compiler can tell)
    # raise and error and stop compilation with proper message
    COMPILE_TIME_ERROR = auto()

    # Read value from variable and push on stack
    # (alternative to PUSH_VARIABLE_ADDRESS -> MEMORY_VARIABLE_READ)
    PUSH_VARIABLE_VALUE = auto()

    # Internal operation when function has parameters
    # Specifies that parameter local variable must be loaded right now
    # (moved from stack, registers) into local argument variable location
    # If there is default value for param - this opcode must be skipped
    LOAD_PARAM_ARGUMENT = auto()

    # Shift current pointer to an struct for given structure field
    STRUCT_FIELD_OFFSET = auto()

    # Return from current function execution to the caller
    FUNCTION_RETURN = auto()

    # Call specified function
    FUNCTION_CALL = auto()
    FUNCTION_CALL_FROM_STACK_POINTER = auto()

    # Typechecker mark to treat current (type) stack value as specified type
    STATIC_TYPE_CAST = auto()

    # Conditional blocks
    # Transformed at LIR into proper JUMP_IF_ZERO instructions
    # TODO(@kirillzhosul): Probably, requires proper refactoring with conditional blocks
    CONDITIONAL_IF = auto()
    CONDITIONAL_DO = auto()
    CONDITIONAL_WHILE = auto()
    CONDITIONAL_FOR = auto()

    CONDITIONAL_ELSE = auto()
    CONDITIONAL_END = auto()

    # On-stack operations
    # TODO(@kirillzhosul): Proper inference of operand size (e.g stack with [A:8B, A:8B, B:8BIT] is meant to deal with A, B or only most significant bytes?)
    STACK_COPY = auto()
    STACK_DROP = auto()
    STACK_SWAP = auto()

    # On-stack arithmetic operations
    ARITHMETIC_PLUS = auto()
    ARITHMETIC_MINUS = auto()
    ARITHMETIC_MULTIPLY = auto()
    ARITHMETIC_DIVIDE = auto()
    ARITHMETIC_MODULUS = auto()

    # On-stack comparison operations
    COMPARE_EQUALS = auto()
    COMPARE_NOT_EQUALS = auto()
    COMPARE_LESS = auto()
    COMPARE_GREATER = auto()
    COMPARE_LESS_EQUALS = auto()
    COMPARE_GREATER_EQUALS = auto()

    # On-stack Logical operations
    LOGICAL_OR = auto()
    LOGICAL_AND = auto()
    LOGICAL_NOT = auto()

    # On-stack bitwise operations
    BITWISE_OR = auto()
    BITWISE_AND = auto()
    BITWISE_XOR = auto()

    # On-stack bit shift operations.
    # Shift semantic: arithmetic / logical type is not clarified
    SHIFT_RIGHT = auto()
    SHIFT_LEFT = auto()

    # On-stack IO for variables memory (read/write)
    # Up to the next layer to decide size of the instruction (e.g read 8/16/32 bytes) from variable
    MEMORY_VARIABLE_READ = auto()
    MEMORY_VARIABLE_WRITE = auto()

    # Additional operations that may/or not be an part of language
    DEBUGGER_BREAKPOINT = auto()


type StructAccessor = tuple[StructureType, str]  # TODO (@kirillzhosul): must refactor


@dataclass
class FunctionCallOperand:
    module: str | None
    func: "Function | str"

    def get_name(self) -> str:
        if isinstance(self.func, str):
            return self.func
        return self.func.name


@dataclass(frozen=True, slots=True)
class FieldAccessor:
    """Syntactic `.field` accessor within a variable accessor chain."""

    field: str


@dataclass(frozen=True, slots=True)
class IndexAccessor:
    """Syntactic `[index]` accessor within a variable accessor chain."""

    index: int | Variable[Type]


@dataclass(frozen=True, slots=True)
class AccessorExprSpec:
    """Unresolved (syntactic) variable accessor expression.

    The parser emits this as an `ACCESSOR_EXPR` placeholder operator without
    resolving any types; the resolve pass (`libgofra.resolve`) expands it into
    concrete address-arithmetic operators (field offsets, index strides,
    pointer dereferences, OOB checks) while resolving the types along the
    accessor chain.
    """

    base: Variable[Type]
    chain: list[FieldAccessor | IndexAccessor]
    is_reference: bool
    token: Token

    def is_direct_expr(self) -> bool:
        """Whether this is a plain variable reference (no chain and no `&` taken)."""
        return not self.is_reference and not self.chain


@dataclass(frozen=True)
class TypecastMeta:
    class Kind(Enum):  # noqa: D106
        REINTERPRET = auto()  # Do nothing at native level
        TRUNCATE = auto()  # Truncate bits of bigger type into smaller type
        EXTEND = auto()  # Extend bits of smaller type into bigger size
        NORMALIZE_BOOL = auto()  # Compare and truncate to 0/1 variant (bool)
        INT_TO_FLOAT = auto()  # Convert integer value into floating point value
        F32_TO_F64 = auto()  # Convert f32 raw bits into f64 bits
        F64_TO_F32 = auto()  # Convert f64 value into f32 raw bits
        FLOAT_TO_INT = (
            auto()
        )  # Convert floating point value into integer value (truncate)

    a: Type
    b: Type
    kind: Kind


@dataclass(frozen=False, slots=True)
class Operator:
    type: OperatorType
    token: Token
    operand: (
        int
        | float
        | str
        | Type
        | StructAccessor
        | FunctionCallOperand
        | AccessorExprSpec
        | Variable[Type]
        | None
    )

    tc_meta: Type | TypecastMeta | None = None

    jumps_to_operator_idx: int | None = None

    @property
    def location(self) -> TokenLocation:
        """Location of an token which corresponds to that operator."""
        return self.token.location

    @property
    def is_call_like(self) -> bool:
        return self.type in (
            OperatorType.FUNCTION_CALL,
            OperatorType.PUSH_FUNCTION_POINTER,
        )
