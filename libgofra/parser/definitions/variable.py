from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.features.feature import Feature
from libgofra.hir.literals import Literal_T
from libgofra.hir.variable import Variable, VariableScopeClass, VariableStorageClass
from libgofra.lexer.keywords import Keyword
from libgofra.lexer.tokens import Token, TokenLocation, TokenType
from libgofra.parser._context import ParserContext
from libgofra.parser.errors.constant_variable_requires_initializer import (
    ConstantVariableRequiresInitializerError,
)
from libgofra.parser.errors.general_name_conflict_error import (
    GeneralNameHolderConflictError,
)
from libgofra.parser.errors.wildcard_cannot_be_used_as_symbol_name import (
    WildcardCannotBeUsedAsSymbolNameError,
)
from libgofra.parser.literals import parse_any_literal
from libgofra.parser.type_parser import (
    parse_concrete_type_from_tokenizer,
)
from libgofra.types import Type
from libgofra.types.inference import infer_type_from_literal

# TODO: attributes for variable definitions


@dataclass(frozen=True, slots=True)
class VariableNameAlreadyDefinedError(DiagnosticSpec):
    code = "variable-name-already-defined"

    name: str
    at: TokenLocation

    def message(self) -> str:
        return f"variable '{self.name}' is already defined"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "redefinition here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("variable names must be unique within their scope",)

    def help(self) -> str | None:
        return "rename the variable, or remove the previous definition"


@dataclass(frozen=True, slots=True)
class _VariableSpec:
    is_const: bool
    is_public: bool
    name: str
    token: Token
    explicit_type: Type | None


def parse_variable_definition(
    scope: ParserContext,
    token: Token,
    *,
    spec_as_public: bool,
) -> None:
    """Parse and define variable starting from type specifier keyword."""
    spec = _parse_variable_spec(scope, token, spec_as_public=spec_as_public)
    _validate_variable_name_redefinition(scope, spec.name, token)

    initializer = _parse_variable_initializer(scope, spec)
    type = _infer_variable_type(scope, spec, initializer)  # noqa: A001

    _define_variable(scope, spec, type, initializer)


def _infer_variable_type(  # noqa: ANN202
    scope: ParserContext,
    spec: _VariableSpec,
    initializer: Literal_T | None,
):
    if spec.explicit_type:
        return spec.explicit_type

    assert scope.module
    assert initializer is not None

    best_fitting = Feature.BEST_FITTING_NUMBER_INFERENCE in scope.config.features
    return infer_type_from_literal(
        initializer,
        types=scope.module.types,
        best_fitting=best_fitting,
    )


def _define_variable(
    context: ParserContext,
    spec: _VariableSpec,
    type: Type,
    initializer: Literal_T | None,
) -> None:
    storage_class = (
        VariableStorageClass.STATIC
        if context.scope.is_global
        else VariableStorageClass.STACK
    )
    scope_class = (
        VariableScopeClass.GLOBAL
        if context.scope.is_global
        else VariableScopeClass.FUNCTION
    )
    context.scope.declare_variable(
        spec.name,
        Variable(
            name=spec.name,
            module=context.module,
            defined_at=spec.token.location,
            type=type,
            is_public=spec.is_public,
            scope_class=scope_class,
            storage_class=storage_class,
            initial_value=initializer,
            is_constant=spec.is_const,
        ),
    )


def _parse_variable_initializer(
    context: ParserContext,
    spec: _VariableSpec,
) -> Literal_T | None:
    if context.peek_token().type == TokenType.ASSIGNMENT:
        context.advance_token()  # consume =
        return parse_any_literal(context)

    if spec.is_const:
        raise FatalError(
            ConstantVariableRequiresInitializerError(
                spec.name,
                context.peek_token().location,
            ),
        )

    return None


def _validate_variable_name_redefinition(
    context: ParserContext,
    name: str,
    token: Token,
) -> None:
    if name in context.scope.variables:
        raise FatalError(
            VariableNameAlreadyDefinedError(
                name=name,
                at=token.location,
            ),
        )

    if name == "_":
        raise FatalError(
            WildcardCannotBeUsedAsSymbolNameError(at=token.location),
        )

    if name_holder := context.scope.lookup(name):
        raise FatalError(
            GeneralNameHolderConflictError(
                name_holder=name_holder,
                conflicting_holder=f"Variable '{name}' at {token.location}",
            ),
        )


def _parse_variable_spec(
    scope: ParserContext,
    modifier_token: Token,
    *,
    spec_as_public: bool,
) -> _VariableSpec:
    assert modifier_token.type == TokenType.KEYWORD and modifier_token.value in (  # noqa: PT018
        Keyword.CONST_DEFINE,
        Keyword.VARIABLE_DEFINE,
    ), "Expected keyword (CONST_DEFINE / VARIABLE_DEFINE modifier)"

    scope.expect_token(TokenType.IDENTIFIER)
    name_token = scope.next_token()

    explicit_type = (
        parse_concrete_type_from_tokenizer(scope)
        if scope.peek_token().type != TokenType.ASSIGNMENT
        else None
    )

    return _VariableSpec(
        name=name_token.text,
        is_public=spec_as_public,
        token=name_token,
        explicit_type=explicit_type,
        is_const=modifier_token.value == Keyword.CONST_DEFINE,
    )
