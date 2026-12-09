from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.feature_flags import FEATURE_ALLOW_SLICES
from libgofra.hir.function import FunctionParameter
from libgofra.hir.variable import Variable
from libgofra.lexer.keywords import Keyword
from libgofra.lexer.tokens import Token, TokenLocation, TokenType
from libgofra.parser._context import ParserContext
from libgofra.parser.errors.unknown_primitive_type import UnknownPrimitiveTypeError
from libgofra.parser.functions.errors import ParserFunctionNoNameError
from libgofra.types import Type
from libgofra.types.composite.array import ArrayType
from libgofra.types.composite.function import FunctionType
from libgofra.types.composite.pointer import PointerType
from libgofra.types.composite.slice import SliceType
from libgofra.types.generics import (
    GenericArrayType,
    GenericFunctionType,
    GenericParameter,
    GenericParameterKind,
    GenericParametrizedType,
    GenericPointerType,
    apply_generic_type_into_concrete,
    get_generic_type_parameters_count,
)


@dataclass(frozen=True, slots=True)
class TypeNameIsNotTypeError(DiagnosticSpec):
    code = "type-name-is-not-type"

    at: TokenLocation

    def message(self) -> str:
        return "name is already taken by a non-type definition"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "name used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the name must refer to a type to be used in a type position",)

    def help(self) -> str | None:
        return "use a type name, or rename the conflicting definition"


@dataclass(frozen=True, slots=True)
class GenericTypeParamsCountMismatchError(DiagnosticSpec):
    code = "generic-type-params-count-mismatch"

    type_name: str
    at: TokenLocation
    expected: int
    got: int

    def message(self) -> str:
        return (
            f"generic type '{self.type_name}' expects {self.expected} type "
            f"parameter(s), got {self.got}"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "generic type used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (f"expected {self.expected} type parameter(s), got {self.got}",)

    def help(self) -> str | None:
        return f"pass exactly {self.expected} type parameter(s)"


@dataclass(frozen=True, slots=True)
class SlicesFeatureDisabledError(DiagnosticSpec):
    code = "slices-feature-disabled"

    at: TokenLocation

    def message(self) -> str:
        return "slices are not enabled in this build"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "slice type used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("slices are currently a work-in-progress feature",)

    def help(self) -> str | None:
        return "enable the slices feature flag, or avoid using slice types"


@dataclass(frozen=True, slots=True)
class ArraySizeIsNotGenericParamError(DiagnosticSpec):
    code = "array-size-is-not-generic-param"

    name: str
    at: TokenLocation

    def message(self) -> str:
        return f"'{self.name}' in array size is not a generic type parameter"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"'{self.name}' used as array size", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            (
                "only integer literals or declared generic value parameters "
                "may be used as array sizes"
            ),
        )

    def help(self) -> str | None:
        return "use an integer literal or a declared generic value parameter"


@dataclass(frozen=True, slots=True)
class InvalidArraySizeQualifierError(DiagnosticSpec):
    code = "invalid-array-size-qualifier"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"expected ']', an integer, or a generic parameter identifier "
            f"in array size, got '{self.token_type_name}'"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "invalid array size here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("array sizes must be integers, empty, or generic value parameters",)

    def help(self) -> str | None:
        return "use an integer, empty brackets, or a generic value parameter"


@dataclass(frozen=True, slots=True)
class ExpectedFunctionNameError(DiagnosticSpec):
    code = "expected-function-name"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return f"expected function name in signature, got '{self.token_type_name}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "function name expected here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("function signatures must declare a name",)

    def help(self) -> str | None:
        return "add a function name in the signature"


@dataclass(frozen=True, slots=True)
class ExpectedParametersOpenBracketError(DiagnosticSpec):
    code = "expected-parameters-open-bracket"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"expected '[' after function name for parameters, "
            f"got '{self.token_type_name}'"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "'[' expected here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("function parameter lists are written in square brackets",)

    def help(self) -> str | None:
        return "add '[' after the function name"


@dataclass(frozen=True, slots=True)
class GenericTypeParamNameAlreadyTakenError(DiagnosticSpec):
    code = "generic-type-param-name-already-taken"

    name: str
    at: TokenLocation

    def message(self) -> str:
        return f"generic type parameter '{self.name}' is already taken"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "generic parameter declared here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("generic type parameter names must be unique",)

    def help(self) -> str | None:
        return "rename the generic type parameter"


# TODO(@kirillzhosul): deep pointer is not allowed
# TODO(@kirillzhosul): distinguish array-of-pointers and pointer-to-array
# TODO(@kirillzhosul): Type parsing is weird (especially new allow_inferring_variable_types) must be separated in complex-type parsing system ?
def parse_concrete_type_from_tokenizer(
    context: ParserContext,
    *,
    allow_inferring_variable_types: bool = False,
) -> Type:
    """Obtain concrete specialized type from parser/lexer.

    For concrete types only substitution (e.g application) of generic is allowed.
    Cannot define another generic type.
    """
    pt = context.peek_token()
    if pt.type == TokenType.STAR:
        return _parse_pointer_type(context)

    if pt.type == TokenType.KEYWORD and pt.value == Keyword.FUNCTION:
        return _parse_function_type(context)

    if pt.type == TokenType.LBRACKET:
        return _parse_slice_type(
            context,
            allow_inferring_variable_types=allow_inferring_variable_types,
        )

    context.expect_token(TokenType.IDENTIFIER)
    t = context.next_token()

    holder = context.scope.lookup(t.text)
    if isinstance(holder, Variable) and allow_inferring_variable_types:
        aggregated_type = holder.type
    else:
        if holder is not None and not isinstance(
            holder,
            Type | GenericParametrizedType,
        ):
            raise FatalError(
                TypeNameIsNotTypeError(at=t.location),
            )
        aggregated_type: Type | GenericParametrizedType | None = holder
        if isinstance(aggregated_type, GenericParametrizedType):
            type_params = consume_concrete_generic_type_parameters(context)
            params_required = get_generic_type_parameters_count(aggregated_type)

            if params_required != len(type_params):
                raise FatalError(
                    GenericTypeParamsCountMismatchError(
                        type_name=t.text,
                        at=t.location,
                        expected=params_required,
                        got=len(type_params),
                    ),
                )
            return apply_generic_type_into_concrete(aggregated_type, type_params)

    if not aggregated_type:
        raise FatalError(
            UnknownPrimitiveTypeError(typename=t.text, at=t.location),
        )

    if context.peek_token().type == TokenType.LBRACKET:
        aggregated_type = _parse_array_suffixes(
            context,
            base=aggregated_type,
            generic_params=None,
        )
        assert isinstance(aggregated_type, ArrayType)

    return aggregated_type


def _parse_pointer_type(context: ParserContext) -> PointerType:
    assert context.peek_token().type == TokenType.STAR  # Must be an pointer
    context.advance_token()
    inner_type = parse_concrete_type_from_tokenizer(
        context,
        allow_inferring_variable_types=False,
    )
    return PointerType(points_to=inner_type)


def _parse_slice_type(
    context: ParserContext,
    *,
    allow_inferring_variable_types: bool = False,
) -> SliceType:
    """Parse `[]T`."""
    if not FEATURE_ALLOW_SLICES:
        raise FatalError(
            SlicesFeatureDisabledError(at=context.peek_token().location),
        )
    context.expect_token(TokenType.LBRACKET)
    context.advance_token()  # consume [
    context.expect_token(TokenType.RBRACKET)
    context.advance_token()  # consume ]

    element_type = parse_concrete_type_from_tokenizer(
        context,
        allow_inferring_variable_types=allow_inferring_variable_types,
    )
    return SliceType(element_type=element_type, memory_location=None)


def _parse_array_suffixes(
    context: ParserContext,
    base: Type | GenericParametrizedType,
    *,
    generic_params: Mapping[str, Token] | None = None,
) -> Type | GenericParametrizedType:
    """Parse `[N][M]...` suffixes after a base type.

    C-style nesting:  int[3][4]  →  Array(Array(int, 4), 3)
    Supports unsized `[]` (elements_count = 0).
    Supports generic value params: `[N]` when N is in `generic_params`.
    """
    dimensions: list[int | GenericParameter] = []

    while context.peek_token().type == TokenType.LBRACKET:
        context.advance_token()  # consume [
        dimensions.append(
            _parse_array_size_qualifier(context, generic_params=generic_params),
        )

    for dim in reversed(dimensions):
        if isinstance(dim, GenericParameter):
            base = GenericArrayType(element_type=base, element_count=dim)
        else:
            assert isinstance(base, Type)
            base = ArrayType(element_type=base, elements_count=dim)

    return base


def _parse_array_size_qualifier(
    context: ParserContext,
    *,
    generic_params: Mapping[str, Token] | None = None,
) -> int | GenericParameter:
    """Parse one `[N]`, `[]`, or `[T]` (generic value param).

    Returns int for concrete size (0 = unsized), or GenericParameter for `[T]`.
    """
    token = context.next_token()

    if token.type == TokenType.RBRACKET:
        return 0  # unsized: int[]

    if token.type == TokenType.INTEGER:
        assert isinstance(token.value, int)
        size = token.value
        context.expect_token(TokenType.RBRACKET)
        _ = context.next_token()
        return size

    if token.type == TokenType.IDENTIFIER:
        name = token.text
        if generic_params is None or name not in generic_params:
            raise FatalError(
                ArraySizeIsNotGenericParamError(
                    name=name,
                    at=token.location,
                ),
            )
        context.expect_token(TokenType.RBRACKET)
        _ = context.next_token()
        return GenericParameter(
            name=name,
            kind=GenericParameterKind.VALUE_PARAM,
        )

    raise FatalError(
        InvalidArraySizeQualifierError(
            token_type_name=token.type.name,
            at=token.location,
        ),
    )


def _parse_function_type(context: ParserContext) -> FunctionType:
    assert context.peek_token().type == TokenType.KEYWORD
    assert context.peek_token().value == Keyword.FUNCTION
    _, function_params, function_return_type = consume_concrete_function_signature(
        context,
        token=context.next_token(),
    )

    return FunctionType(
        return_type=function_return_type,
        parameter_types=[p.type for p in function_params],
    )


def consume_concrete_function_signature(
    context: ParserContext,
    token: Token,
) -> tuple[str, list[FunctionParameter], Type]:
    """Consume parser context into function signature assuming given token is `function` keyword.

    Returns function name and signature types (`in` and `out).
    """
    return_type = parse_concrete_type_from_tokenizer(context)

    name_token = context.next_token()

    if not name_token:
        raise FatalError(
            ParserFunctionNoNameError(at=token.location),
        )
    if name_token.type != TokenType.IDENTIFIER:
        raise FatalError(
            ExpectedFunctionNameError(
                token_type_name=name_token.type.name,
                at=name_token.location,
            ),
        )
    function_name = name_token.text
    parameters = parse_function_type_parameters(context)

    return function_name, parameters, return_type


def consume_type_function_signature(
    context: ParserContext,
    token: Token,
    generic_type_params: Mapping[str, Token],
) -> tuple[
    str,
    list[tuple[str, Type | GenericParametrizedType]],
    Type | GenericParametrizedType,
]:
    """Consume parser context into generic | concrete function signature assuming given token is `function` keyword.

    Although, gofra does not have generic functions now - this parser consumes generic functions for type system(!)

    Returns function name and signature types (`in` and `out`).
    """
    return_type = parse_generic_type_alias_from_tokenizer(
        context,
        generic_type_params=generic_type_params,
    )

    name_token = context.next_token()

    if not name_token:
        raise FatalError(
            ParserFunctionNoNameError(at=token.location),
        )
    if name_token.type != TokenType.IDENTIFIER:
        raise FatalError(
            ExpectedFunctionNameError(
                token_type_name=name_token.type.name,
                at=name_token.location,
            ),
        )
    function_name = name_token.text
    parameters = parse_generic_function_type_parameters(
        context,
        generic_type_params=generic_type_params,
    )

    return function_name, parameters, return_type


def parse_generic_function_type_parameters(
    context: ParserContext,
    generic_type_params: Mapping[str, Token],
) -> list[tuple[str, Type | GenericParametrizedType]]:
    # TODO: Refactor with `parse_function_parameters`, same functions except generic type
    parameters: list[tuple[str, Type | GenericParametrizedType]] = []

    if (paren_token := context.next_token()) and paren_token.type != TokenType.LBRACKET:
        raise FatalError(
            ExpectedParametersOpenBracketError(
                token_type_name=paren_token.type.name,
                at=paren_token.location,
            ),
        )

    while token := context.peek_token():
        if token.type == TokenType.RBRACKET:
            break
        parameters.append(
            (
                "",
                parse_generic_type_alias_from_tokenizer(
                    context,
                    generic_type_params=generic_type_params,
                ),
            ),
        )
        t = context.peek_token()
        if t.type == TokenType.RBRACKET:
            break
        if t.type == TokenType.IDENTIFIER:
            parameters[-1] = (t.text, parameters[-1][1])
            context.next_token()
            if context.peek_token().type == TokenType.RBRACKET:
                break
        context.expect_token(TokenType.COMMA)
        _ = context.next_token()
    _ = context.next_token()
    return parameters


def parse_function_type_parameters(
    context: ParserContext,
) -> list[FunctionParameter]:
    parameters: list[FunctionParameter] = []

    if (paren_token := context.next_token()) and paren_token.type != TokenType.LBRACKET:
        raise FatalError(
            ExpectedParametersOpenBracketError(
                token_type_name=paren_token.type.name,
                at=paren_token.location,
            ),
        )

    while token := context.peek_token():
        if token.type == TokenType.RBRACKET:
            break

        var_t = parse_concrete_type_from_tokenizer(context)

        context.expect_token(TokenType.IDENTIFIER)
        t = context.next_token()

        parameters.append(FunctionParameter(t.text, var_t))

        if context.peek_token().type == TokenType.COMMA:
            _ = context.next_token()  # Next

        elif context.peek_token().type == TokenType.RBRACKET:
            break  # Finished decl

    _ = context.next_token()

    return parameters


def parse_generic_type_alias_from_tokenizer(
    context: ParserContext,
    *,
    generic_type_params: Mapping[str, Token],
) -> Type | GenericParametrizedType:
    if generic_type_params:
        for generic_type_param in generic_type_params.values():
            if context.scope.lookup(generic_type_param.text):
                raise FatalError(
                    GenericTypeParamNameAlreadyTakenError(
                        name=generic_type_param.text,
                        at=generic_type_param.location,
                    ),
                )

    if context.peek_token().type == TokenType.STAR:
        context.advance_token()
        points_to = parse_generic_type_alias_from_tokenizer(
            context,
            generic_type_params=generic_type_params,
        )

        if isinstance(points_to, GenericParametrizedType):
            return GenericPointerType(points_to=points_to)

        return PointerType(points_to=points_to)

    if (
        context.peek_token().type == TokenType.KEYWORD
        and context.peek_token().value == Keyword.FUNCTION
    ):
        _token = context.next_token()
        _, function_params, function_return_type = consume_type_function_signature(
            context,
            token=_token,
            generic_type_params=generic_type_params,
        )

        anonymous_function_params = [t for _, t in function_params]
        has_generic_parametrized_param = any(
            isinstance(p, GenericParametrizedType) for p in anonymous_function_params
        )
        if (
            isinstance(function_return_type, GenericParametrizedType)
            or has_generic_parametrized_param
        ):
            return GenericFunctionType(
                return_value=function_return_type,
                parameters=anonymous_function_params,
            )
        anonymous_function_params = cast(
            "Sequence[Type]",
            anonymous_function_params,
        )  # Unsafe, but we check above
        return FunctionType(
            return_type=function_return_type,
            parameter_types=anonymous_function_params,
        )
    context.expect_token(TokenType.IDENTIFIER)
    token = context.next_token()
    typename = token.text

    holder = context.scope.lookup(typename)
    if holder is not None and not isinstance(holder, Type | GenericParametrizedType):
        raise FatalError(
            TypeNameIsNotTypeError(at=token.location),
        )
    base_t: Type | GenericParametrizedType | None
    base_t = holder

    if typename in generic_type_params:
        base_t = GenericParameter(
            name=typename,
            kind=GenericParameterKind.TYPE_PARAM,
        )

    if not base_t:
        raise FatalError(
            UnknownPrimitiveTypeError(typename=typename, at=token.location),
        )

    if context.peek_token().type == TokenType.LBRACKET:
        base_t = _parse_array_suffixes(
            context,
            base_t,
            generic_params=generic_type_params,
        )

    return base_t


def consume_concrete_generic_type_parameters(
    context: ParserContext,
) -> Mapping[str, Type | int]:
    generic_type_params: Mapping[str, Type | int] = {}
    if context.peek_token().type == TokenType.LCURLY:
        context.advance_token()
        # Generic type
        generic_type_params = _consume_concrete_generic_type_parameters_list(context)
        context.expect_token(TokenType.RCURLY)
        context.advance_token()

    return generic_type_params


def _consume_concrete_generic_type_parameters_list(
    context: ParserContext,
) -> Mapping[str, Type | int]:
    type_params: Mapping[
        str,
        Type | int,
    ] = {}  # TODO(@kirillzhosul): Named type but also can be value argument (param)
    while token := context.peek_token():
        if token.type == TokenType.RCURLY:
            break
        context.expect_token(TokenType.IDENTIFIER)
        typename_token = context.next_token()

        context.expect_token(TokenType.ASSIGNMENT)
        context.advance_token()

        typename = typename_token.text

        if context.peek_token().type == TokenType.INTEGER:
            tok = context.next_token()
            assert isinstance(tok.value, int)
            type_params[typename] = tok.value
        else:
            type_params[typename] = parse_concrete_type_from_tokenizer(
                context,
                allow_inferring_variable_types=False,
            )

        t = context.peek_token()
        if t.type == TokenType.RCURLY:
            break
        context.expect_token(TokenType.COMMA)
        _ = context.next_token()
    return type_params


def consume_generic_type_parameters(context: ParserContext) -> Mapping[str, Token]:
    """Consume parameters for generic type definition if specified (e.g cursor points at `{`.

    e.g X{T, N}
    Otherwise returns empty type parameters.
    """
    generic_type_params: Mapping[str, Token] = {}
    if context.peek_token().type == TokenType.LCURLY:
        context.advance_token()
        # Generic type
        generic_type_params = _consume_generic_type_parameters_list(context)
        context.expect_token(TokenType.RCURLY)
        context.advance_token()

    return generic_type_params


def _consume_generic_type_parameters_list(
    context: ParserContext,
) -> Mapping[str, Token]:
    """Read `consume_generic_type_parameters`."""
    type_params: Mapping[str, Token] = {}
    while token := context.peek_token():
        if token.type == TokenType.RCURLY:
            break
        context.expect_token(TokenType.IDENTIFIER)
        t_token = context.next_token()
        type_params[t_token.text] = t_token
        t = context.peek_token()
        if t.type == TokenType.RCURLY:
            break
        context.expect_token(TokenType.COMMA)
        _ = context.next_token()
    return type_params
