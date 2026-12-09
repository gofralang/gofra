from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, cast

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.hir.operator import OperatorType
from libgofra.hir.variable import Variable, VariableScopeClass, VariableStorageClass
from libgofra.lexer.keywords import Keyword
from libgofra.lexer.tokens import Token, TokenLocation, TokenType
from libgofra.parser._context import ParserContext
from libgofra.parser.exceptions import (
    ParserEmptyIfBodyError,
    ParserEndAfterWhileError,
    ParserEndWithoutContextError,
    ParserNoWhileConditionOperatorsError,
    ParserNoWhileOrForBeforeDoError,
)
from libgofra.types._base import Type
from libgofra.types.composite.array import ArrayType
from libgofra.types.composite.pointer import PointerMemoryLocation, PointerType
from libgofra.types.primitive.integers import I64Type


@dataclass(frozen=True, slots=True)
class RangeQualifierForeach:
    iterator: Variable[Type]
    iterable: Variable[ArrayType]
    step: Literal[1] = 1


@dataclass(frozen=True, slots=True)
class RangeQualifierRange:
    iterator: Variable[Type]
    a: int
    b: int | Variable[Type]
    step: int = 1


type RangeQualifier = RangeQualifierForeach | RangeQualifierRange


@dataclass(frozen=True, slots=True)
class ElseWithoutContextError(DiagnosticSpec):
    code = "else-without-context"

    at: TokenLocation

    def message(self) -> str:
        return "'else' without an enclosing conditional context"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'else' used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("'else' must follow an 'if' block",)

    def help(self) -> str | None:
        return "add a preceding 'if' block, or remove the 'else'"


@dataclass(frozen=True, slots=True)
class ElseWithoutIfError(DiagnosticSpec):
    code = "else-without-if"

    at: TokenLocation

    def message(self) -> str:
        return "'else' without an 'if'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'else' used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("'else' can only follow an 'if' block",)

    def help(self) -> str | None:
        return "place the 'else' immediately after an 'if' block"


@dataclass(frozen=True, slots=True)
class ForIteratorIsNotIdentifierError(DiagnosticSpec):
    code = "for-iterator-is-not-identifier"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"'for' loop expected an identifier as the iterator, "
            f"got '{self.token_type_name}'"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "not an identifier", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the 'for' loop iterator must be an identifier",)

    def help(self) -> str | None:
        return "use an identifier as the 'for' loop iterator"


@dataclass(frozen=True, slots=True)
class ForIteratorConflictsWithNonI64VariableError(DiagnosticSpec):
    code = "for-iterator-conflicts-with-non-i64-variable"

    name: str
    at: TokenLocation
    holder_type_name: str

    def message(self) -> str:
        return (
            f"'for' loop iterator '{self.name}' conflicts with an existing "
            f"variable of type '{self.holder_type_name}'"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "iterator name used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("an iterator that reuses an existing variable must be an i64",)

    def help(self) -> str | None:
        return "use another name for the iterator, or make the variable an i64"


@dataclass(frozen=True, slots=True)
class ExpectedInKeywordError(DiagnosticSpec):
    code = "expected-in-keyword"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return f"expected 'in' keyword in 'for' block, got '{self.token_type_name}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'in' expected here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("'for' loops are written as `for <name> in <range>`",)

    def help(self) -> str | None:
        return "add the 'in' keyword after the iterator name"


@dataclass(frozen=True, slots=True)
class UnknownVariableInForLoopError(DiagnosticSpec):
    code = "unknown-variable-in-for-loop"

    name: str
    at: TokenLocation

    def message(self) -> str:
        return f"unknown variable '{self.name}' in 'for' loop"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"unknown variable '{self.name}'", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the variable must be defined before it can be used",)

    def help(self) -> str | None:
        return "declare the variable, or check the spelling"


@dataclass(frozen=True, slots=True)
class ForRangeBoundHasInvalidTypeError(DiagnosticSpec):
    code = "for-range-bound-has-invalid-type"

    name: str
    at: TokenLocation
    holder_type_name: str

    def message(self) -> str:
        return (
            f"range bound '{self.name}' has type '{self.holder_type_name}', "
            f"expected i64 or an array"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "range bound used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("range bounds must be i64 or array types",)

    def help(self) -> str | None:
        return "use an i64 value or an array as the range bound"


@dataclass(frozen=True, slots=True)
class StackLocatedIterableProhibitedError(DiagnosticSpec):
    code = "stack-located-iterable-prohibited"

    at: TokenLocation

    def message(self) -> str:
        return "cannot use a stack-located value as the iterable"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "stack-located iterable used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "using a stack-located iterable currently leads to segmentation faults",
        )

    def help(self) -> str | None:
        return "use a globally-located array as the iterable"


@dataclass(frozen=True, slots=True)
class IterableIsNotArrayError(DiagnosticSpec):
    code = "iterable-is-not-array"

    name: str
    at: TokenLocation
    holder_type_name: str

    def message(self) -> str:
        return f"'{self.name}' has type '{self.holder_type_name}', expected an array"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "iterable used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the iterable in a 'for-each' loop must be an array",)

    def help(self) -> str | None:
        return "use an array as the iterable"


@dataclass(frozen=True, slots=True)
class ConstantIterableProhibitedError(DiagnosticSpec):
    code = "constant-iterable-prohibited"

    name: str
    at: TokenLocation

    def message(self) -> str:
        return f"cannot use const '{self.name}' as the iterable"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "const iterable used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("using a const value as the iterable is not supported yet",)

    def help(self) -> str | None:
        return "use a non-const array as the iterable"


@dataclass(frozen=True, slots=True)
class InvalidForRangeQualifierError(DiagnosticSpec):
    code = "invalid-for-range-qualifier"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"'for' loop expects an integer or an identifier as the range "
            f"qualifier, got '{self.token_type_name}'"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "invalid range qualifier", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the range qualifier must be an integer or an identifier",)

    def help(self) -> str | None:
        return "use an integer or an identifier as the range qualifier"


def consume_conditional_block_keyword_from_token(
    context: ParserContext,
    token: Token,
) -> None:
    assert isinstance(token.value, Keyword)
    match token.value:
        case Keyword.IF:
            return context.push_new_operator(
                type=OperatorType.CONDITIONAL_IF,
                token=token,
                is_contextual=True,
            )
        case Keyword.DO:
            if not context.has_context_stack():
                raise FatalError(
                    ParserNoWhileOrForBeforeDoError(do_token=token),
                )

            operator_while_idx, context_loop, compiler_loop_metadata = (
                context.pop_context_stack()
            )
            if context_loop.type not in (
                OperatorType.CONDITIONAL_WHILE,
                OperatorType.CONDITIONAL_FOR,
            ):
                raise FatalError(
                    ParserNoWhileOrForBeforeDoError(do_token=token),
                )

            # Code below was used to deal with while only
            # but we introduced `for` and this code is not modified
            # By logic this code works but requires refactoring and proper error messages
            loop_condition_len = context.current_operator - operator_while_idx - 1
            if loop_condition_len == 0:
                # TODO(@kirillzhosul): Allow to specify/treat this as an warning or something like that
                # as this prevents UB and not a proper error
                raise FatalError(
                    ParserNoWhileConditionOperatorsError(
                        while_token=context_loop.token,
                    ),
                )

            context.push_new_operator(
                type=OperatorType.CONDITIONAL_DO,
                token=token,
                is_contextual=True,
            )
            if context_loop.type == OperatorType.CONDITIONAL_FOR:
                # Propagate compiler metadata on for iterator
                # to the `do` block so `end` can spill syntactical sugar
                loop_context = context.pop_context_stack()
                context.context_stack.append(
                    (*loop_context[:2], compiler_loop_metadata),
                )
            context.operators[-1].jumps_to_operator_idx = operator_while_idx
            return None
        case Keyword.WHILE:
            return context.push_new_operator(
                type=OperatorType.CONDITIONAL_WHILE,
                token=token,
                is_contextual=True,
            )
        case Keyword.ELSE:
            if not context.has_context_stack():
                raise FatalError(
                    ElseWithoutContextError(at=token.location),
                )

            if_idx, if_operator, _ = context.context_stack[-1]  # peek
            if if_operator.type != OperatorType.CONDITIONAL_IF:
                raise FatalError(
                    ElseWithoutIfError(at=token.location),
                )

            context.push_new_operator(
                type=OperatorType.CONDITIONAL_ELSE,
                token=token,
                is_contextual=True,
            )

            else_idx, _, _ = context.context_stack[-1]
            # Mark else on if to backpatch
            context.operators[else_idx].jumps_to_operator_idx = if_idx

            if_operator.jumps_to_operator_idx = else_idx
            return None
        case Keyword.FOR:
            qualifier = parse_for_range_qualifier(context, token)
            context.expect_token(TokenType.KEYWORD)
            # TODO(@kirillzhosul): Mostly requires reworking HIR into single HIR load-and-store instruction
            # Code below adds some syntactical sugar which is inlined here

            return unwrap_for_operators_syntactical_sugar(
                context,
                token,
                qualifier=qualifier,
            )
        case Keyword.END:
            if not context.has_context_stack():
                raise FatalError(
                    ParserEndWithoutContextError(end_token=token),
                )

            context_operator_idx, context_operator, loop_compiler_metadata = (
                context.pop_context_stack()
            )

            if context_operator.type == OperatorType.CONDITIONAL_DO:
                assert context_operator.jumps_to_operator_idx is not None
                loop_block_start = context.operators[
                    context_operator.jumps_to_operator_idx
                ]
                if loop_block_start.type == OperatorType.CONDITIONAL_FOR:
                    assert loop_compiler_metadata

                    # Here we have compiler metadata for `for` loop syntactical sugar
                    qualifier = loop_compiler_metadata

                    assert qualifier.step != 0, (
                        "Step must be non-zero as being implicit infinite loop"
                    )
                    if isinstance(qualifier, RangeQualifierRange):
                        step_abs = abs(qualifier.step)
                        step_op = (
                            OperatorType.ARITHMETIC_PLUS
                            if qualifier.step > 0
                            else OperatorType.ARITHMETIC_MINUS
                        )
                        # Gofra: `&iterator iterator 1 + !<`
                        context.push_new_operator(
                            OperatorType.PUSH_VARIABLE_ADDRESS,
                            token=token,
                            operand=qualifier.iterator.name,
                        )
                        operators_read_sint64_variable(
                            context,
                            token,
                            variable=qualifier.iterator,
                        )
                        context.push_new_operator(
                            OperatorType.PUSH_INTEGER,
                            token=token,
                            operand=step_abs,
                        )
                        context.push_new_operator(step_op, token)
                        context.push_new_operator(
                            OperatorType.MEMORY_VARIABLE_WRITE,
                            token,
                        )
                    else:
                        assert qualifier.step == 1
                        context.push_new_operator(
                            OperatorType.PUSH_VARIABLE_ADDRESS,
                            token=token,
                            operand=qualifier.iterator.name,
                        )
                        context.push_new_operator(
                            OperatorType.PUSH_VARIABLE_VALUE,
                            token=token,
                            operand=qualifier.iterator.name,
                        )
                        context.push_new_operator(
                            OperatorType.PUSH_INTEGER,
                            token=token,
                            operand=qualifier.iterable.type.element_type.size_in_bytes,
                        )
                        context.push_new_operator(OperatorType.ARITHMETIC_PLUS, token)
                        context.push_new_operator(
                            OperatorType.MEMORY_VARIABLE_WRITE,
                            token,
                        )
            context.push_new_operator(
                type=OperatorType.CONDITIONAL_END,
                token=token,
                is_contextual=False,
            )
            prev_context_jumps_at = context_operator.jumps_to_operator_idx
            if context_operator.type != OperatorType.CONDITIONAL_ELSE:
                context_operator.jumps_to_operator_idx = context.current_operator - 1

            match context_operator.type:
                case OperatorType.CONDITIONAL_DO:
                    context.operators[-1].jumps_to_operator_idx = prev_context_jumps_at
                case OperatorType.CONDITIONAL_IF:
                    if_body_size = context.current_operator - context_operator_idx - 2
                    if if_body_size == 0:
                        raise FatalError(
                            ParserEmptyIfBodyError(if_token=context_operator.token),
                        )
                case OperatorType.CONDITIONAL_WHILE:
                    raise FatalError(
                        ParserEndAfterWhileError(end_token=token),
                    )
                case OperatorType.CONDITIONAL_ELSE:
                    if_idx, if_op, _ = context.pop_context_stack()

                    else_op = context_operator
                    else_idx = if_op.jumps_to_operator_idx
                    assert else_idx is not None
                    assert else_op.type == OperatorType.CONDITIONAL_ELSE, else_op.type
                    assert context.operators[if_idx].type == OperatorType.CONDITIONAL_IF

                    else_op.jumps_to_operator_idx = context.current_operator - 1
                case _:
                    raise AssertionError(context_operator.type)

            return None
        case _:
            raise AssertionError
    return None


def parse_for_range_qualifier(
    context: ParserContext,
    token: Token,
) -> RangeQualifier:
    iterator_identifier = context.next_token()
    if iterator_identifier.type != TokenType.IDENTIFIER:
        raise FatalError(
            ForIteratorIsNotIdentifierError(
                token_type_name=iterator_identifier.type.name,
                at=iterator_identifier.location,
            ),
        )

    iterator_varname = iterator_identifier.text
    if holder := context.scope.lookup(iterator_varname):
        if isinstance(holder, Variable) and not isinstance(holder.type, I64Type):
            # TODO(@kirillzhosul): Saying about i64 but may be back-patched
            # TODO(@kirillzhosul): proper name holder error
            raise FatalError(
                ForIteratorConflictsWithNonI64VariableError(
                    name=iterator_varname,
                    at=token.location,
                    holder_type_name=str(holder.type),
                ),
            )
    else:
        context.scope.declare_variable(
            iterator_varname,
            Variable(
                name=iterator_varname,
                module=context.module,
                defined_at=iterator_identifier.location,
                storage_class=VariableStorageClass.STACK,
                scope_class=VariableScopeClass.FUNCTION,
                type=I64Type(),
                is_constant=False,
            ),
        )

    iterator = context.scope.variables[iterator_varname]
    in_token = context.next_token()
    if in_token.type != TokenType.KEYWORD or in_token.value != Keyword.IN:
        raise FatalError(
            ExpectedInKeywordError(
                token_type_name=in_token.type.name,
                at=in_token.location,
            ),
        )

    # Consume range qualifier

    # TODO(@kirillzhosul): Requires more generic refactor

    if context.peek_token().type == TokenType.IDENTIFIER:
        iterable_identifier_tok = context.next_token()
        if context.peek_token().type == TokenType.DOT_DOT:
            context.push_token_back_upfront_peeked(iterable_identifier_tok)
            range_from_qualifier_name = context.next_token().text

            range_from_qualifier = context.scope.lookup(range_from_qualifier_name)
            if not range_from_qualifier:
                raise FatalError(
                    UnknownVariableInForLoopError(
                        name=range_from_qualifier_name,
                        at=token.location,
                    ),
                )
            if isinstance(range_from_qualifier, Variable) and not isinstance(
                range_from_qualifier.type,
                (I64Type, ArrayType),
            ):
                raise FatalError(
                    ForRangeBoundHasInvalidTypeError(
                        name=range_from_qualifier_name,
                        at=in_token.location,
                        holder_type_name=str(range_from_qualifier.type),
                    ),
                )
        else:
            iterable_identifier_name = iterable_identifier_tok.text

            iterable = context.scope.lookup(iterable_identifier_name)

            if not iterable:
                raise FatalError(
                    UnknownVariableInForLoopError(
                        name=iterable_identifier_name,
                        at=iterable_identifier_tok.location,
                    ),
                )
            assert isinstance(iterable, Variable)
            if iterable.storage_class == VariableStorageClass.STACK:
                raise FatalError(
                    StackLocatedIterableProhibitedError(at=token.location),
                )
            if not isinstance(iterable.type, ArrayType):
                raise FatalError(
                    IterableIsNotArrayError(
                        name=iterable_identifier_name,
                        at=in_token.location,
                        holder_type_name=str(iterable.type),
                    ),
                )
            iterable = cast("Variable[ArrayType]", iterable)
            assert iterable.type.element_type.size_in_bytes == 8, (
                "Expected iterable that has elements of byte size 8 only"
            )

            # Back-patch iterator defined before as now we know that we iterate array
            # TODO: must not bypass `declare_variable` - redeclare properly
            context.scope.variables[iterator_varname] = Variable(
                module=context.module,
                name=iterator_varname,
                defined_at=iterator_identifier.location,
                storage_class=VariableStorageClass.STACK,
                scope_class=VariableScopeClass.FUNCTION,
                type=PointerType(
                    points_to=iterable.type.element_type,
                    memory_location={
                        VariableStorageClass.STACK: PointerMemoryLocation.STACK,
                        VariableStorageClass.STATIC: PointerMemoryLocation.STATIC,
                    }[iterable.storage_class],
                ),
                is_constant=False,
            )

            if iterable.is_constant:
                raise FatalError(
                    ConstantIterableProhibitedError(
                        name=iterable.name,
                        at=token.location,
                    ),
                )
            return RangeQualifierForeach(
                iterator=iterator,
                iterable=iterable,
            )

    elif context.peek_token().type != TokenType.INTEGER:
        raise FatalError(
            InvalidForRangeQualifierError(
                token_type_name=context.peek_token().type.name,
                at=in_token.location,
            ),
        )

    step = 1
    # Probably - an range qualifier (`x..n`)
    # at least currently only this is allowed
    range_from_qualifier = cast("int", (context.next_token().value))
    context.expect_token(TokenType.DOT_DOT)
    context.next_token()
    if context.peek_token().type == TokenType.INTEGER:
        range_to_qualifier = cast("int", (context.next_token().value))
        step = 1 if range_to_qualifier >= range_from_qualifier else -1
    elif context.peek_token().type == TokenType.IDENTIFIER:
        range_to_qualifier_name = context.next_token().text

        range_to_qualifier = context.scope.lookup(range_to_qualifier_name)
        if not range_to_qualifier:
            raise FatalError(
                UnknownVariableInForLoopError(
                    name=range_to_qualifier_name,
                    at=token.location,
                ),
            )
        if isinstance(range_to_qualifier, Variable) and not isinstance(
            range_to_qualifier.type,
            (I64Type, ArrayType),
        ):
            raise FatalError(
                ForRangeBoundHasInvalidTypeError(
                    name=range_to_qualifier_name,
                    at=in_token.location,
                    holder_type_name=str(range_to_qualifier.type),
                ),
            )

        assert isinstance(range_to_qualifier, Variable)
    else:
        raise FatalError(
            InvalidForRangeQualifierError(
                token_type_name=context.peek_token().type.name,
                at=context.peek_token().location,
            ),
        )

    return RangeQualifierRange(
        iterator=iterator,
        a=range_from_qualifier,
        b=range_to_qualifier,
        step=step,
    )


def unwrap_for_operators_syntactical_sugar(
    context: ParserContext,
    token: Token,
    qualifier: RangeQualifier,
) -> None:
    assert qualifier.step != 0, "Step must be non-zero as being implicit infinite loop"
    if isinstance(qualifier, RangeQualifierRange):
        a = qualifier.a
        b = qualifier.b
        step = qualifier.step

        # Initializer block: Set initial value for iterator
        operators_set_sint64_variable(
            context,
            token,
            value=a,
            variable=qualifier.iterator,
        )

        context.push_new_operator(
            OperatorType.CONDITIONAL_FOR,
            token,
            is_contextual=True,
        )
        loop_context = context.pop_context_stack()
        context.context_stack.append((*loop_context[:2], qualifier))

        operators_read_sint64_variable(context, token, variable=qualifier.iterator)

        if isinstance(b, Variable):
            if isinstance(b.type, I64Type):
                operators_read_sint64_variable(context, token, variable=b)
            else:
                assert isinstance(b.type, ArrayType)
                context.push_new_operator(
                    OperatorType.PUSH_INTEGER,
                    token=token,
                    operand=b.type.elements_count,
                )
        else:
            context.push_new_operator(
                OperatorType.PUSH_INTEGER,
                token=token,
                operand=b,
            )

        compare_op = (
            OperatorType.COMPARE_LESS if step > 0 else OperatorType.COMPARE_GREATER
        )
        context.push_new_operator(compare_op, token=token)
        return
    assert isinstance(qualifier, RangeQualifierForeach)

    # Initializer block: Set initial value for iterator
    # For for-each it is idx = *iterable
    context.push_new_operator(
        OperatorType.PUSH_VARIABLE_ADDRESS,
        token=token,
        operand=qualifier.iterator.name,
    )

    context.push_new_operator(
        OperatorType.PUSH_VARIABLE_ADDRESS,
        token=token,
        operand=qualifier.iterable.name,
    )
    context.push_new_operator(
        OperatorType.MEMORY_VARIABLE_WRITE,
        token=token,
    )

    context.push_new_operator(
        OperatorType.CONDITIONAL_FOR,
        token,
        is_contextual=True,
    )
    loop_context = context.pop_context_stack()
    context.context_stack.append((*loop_context[:2], qualifier))

    context.push_new_operator(
        OperatorType.PUSH_VARIABLE_VALUE,
        token=token,
        operand=qualifier.iterator.name,
    )
    context.push_new_operator(
        OperatorType.STATIC_TYPE_CAST,
        token=token,
        operand=I64Type(),
    )

    assert isinstance(qualifier.iterable.type, ArrayType)
    # *X (X is array type), iterator as pointer within iterable
    context.push_new_operator(
        OperatorType.PUSH_VARIABLE_ADDRESS,
        token=token,
        operand=qualifier.iterable.name,
    )

    # *X and *X but first must be already advanced as being an iterator
    iterable_t = qualifier.iterable.type
    end_of_array_offset = iterable_t.element_type.size_in_bytes * (
        iterable_t.elements_count
    )
    context.push_new_operator(
        OperatorType.PUSH_INTEGER,
        token=token,
        operand=end_of_array_offset,
    )
    context.push_new_operator(OperatorType.ARITHMETIC_PLUS, token=token)
    assert qualifier.step == 1
    context.push_new_operator(
        OperatorType.STATIC_TYPE_CAST,
        token=token,
        operand=I64Type(),
    )

    # Compares *X and *X (second must be greater until we reached end of array memory blob)
    context.push_new_operator(OperatorType.COMPARE_LESS, token=token)
    return
    # Requires syntactical sugar to be added to the close context block


def operators_read_sint64_variable(
    context: ParserContext,
    token: Token,
    variable: Variable[Type],
) -> None:
    """Write operators to read specified variable onto stack."""
    # TODO(@kirillzhosul): This probably must form new HIR operation after we rework memory I/O and other stuff
    context.push_new_operator(
        OperatorType.PUSH_VARIABLE_VALUE,
        token=token,
        operand=variable.name,
    )


def operators_set_sint64_variable(
    context: ParserContext,
    token: Token,
    value: int,
    variable: Variable[Type],
) -> None:
    """Write operators to set specified variable given value."""
    # TODO(@kirillzhosul): This probably must form new HIR operation after we rework memory I/O and other stuff
    context.push_new_operator(
        OperatorType.PUSH_VARIABLE_ADDRESS,
        token=token,
        operand=variable.name,
    )
    context.push_new_operator(
        OperatorType.PUSH_INTEGER,
        token=token,
        operand=value,
    )
    context.push_new_operator(
        OperatorType.MEMORY_VARIABLE_WRITE,
        token=token,
    )
