from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.hir.module import Module
from libgofra.hir.operator import (
    AccessorExprSpec,
    FieldAccessor,
    IndexAccessor,
    OperatorType,
)
from libgofra.hir.variable import Variable
from libgofra.lexer.tokens import Token, TokenLocation, TokenType
from libgofra.parser._context import ParserContext


@dataclass(frozen=True, slots=True)
class InvalidIndexInsideBracketsError(DiagnosticSpec):
    code = "invalid-index-inside-brackets"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"expected an integer or an identifier as the index, "
            f"got '{self.token_type_name}'"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "invalid index here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("indices must be integer literals or identifiers",)

    def help(self) -> str | None:
        return "use an integer literal or an identifier as the index"


@dataclass(frozen=True, slots=True)
class ExpectedClosingBracketAfterIndexError(DiagnosticSpec):
    code = "expected-closing-bracket-after-index"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return f"expected ']' after index, got '{self.token_type_name}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "']' expected here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("index accessors are written as `[index]`",)

    def help(self) -> str | None:
        return "add the missing ']' after the index"


@dataclass(frozen=True, slots=True)
class UnknownIndexVariableError(DiagnosticSpec):
    code = "unknown-index-variable"

    name: str
    at: TokenLocation

    def message(self) -> str:
        return f"unknown variable '{self.name}' used as index"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"unknown variable '{self.name}'", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("the index variable must be defined before it is used",)

    def help(self) -> str | None:
        return "declare the variable, or check the spelling"


@dataclass(frozen=True, slots=True)
class FieldAccessorIsNotIdentifierError(DiagnosticSpec):
    code = "field-accessor-is-not-identifier"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"expected a field accessor identifier after '.', "
            f"got '{self.token_type_name}'"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "not an identifier", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("field accessors are written as `.field`",)

    def help(self) -> str | None:
        return "use an identifier as the field name"


def try_parse_variable_accessor_expr(
    context: ParserContext,
    token: Token,
    *,
    is_reference: bool = False,
) -> bool:
    """Parse a variable accessor expression into a syntactic placeholder.

    The parser only resolves names (scope lookups) and consumes the accessor
    chain tokens; all type resolution and lowering into concrete operators is
    deferred to the resolve pass (`libgofra.resolve`).
    """
    spec = _try_parse_variable_accesor_expr_spec(
        context,
        token,
        is_reference=is_reference,
    )
    if spec is None:
        return False

    context.push_new_operator(
        type=OperatorType.ACCESSOR_EXPR,
        token=token,
        operand=spec,
    )
    return True


def _try_parse_variable_accesor_expr_spec(
    context: ParserContext,
    token: Token,
    *,
    is_reference: bool = False,
) -> AccessorExprSpec | None:
    assert token.type == TokenType.IDENTIFIER
    # Token used for lowering errors (original identifier, before any
    # module-qualified remapping below)
    spec_token = token
    varname = token.text

    variable = context.scope.lookup(varname)
    if variable is None:
        return None

    # TODO(@kirillzhosul): Weird logic based on accessor expr resolution
    if isinstance(variable, Module):
        if context.peek_token().type != TokenType.DOT:
            return None
        context.advance_token()
        name_token = context.next_token()
        if name_token.type != TokenType.IDENTIFIER:
            raise FatalError(
                FieldAccessorIsNotIdentifierError(
                    at=name_token.location,
                    token_type_name=name_token.type.name,
                ),
            )

        module = variable

        variable = module.variables.get(name_token.text)
        if variable is None or not isinstance(variable, Variable):
            return None
        token = name_token

    if not isinstance(variable, Variable):
        return None

    chain: list[FieldAccessor | IndexAccessor] = []

    # There, we have an finite referenced object
    # e.g `a.x` and we are after `a`

    while True:
        accessor_token = context.peek_token()

        if accessor_token.type == TokenType.LBRACKET:
            context.advance_token()  # Consume LBRACKET

            elements_token = context.next_token()
            if elements_token.type not in (TokenType.INTEGER, TokenType.IDENTIFIER):
                raise FatalError(
                    InvalidIndexInsideBracketsError(
                        token_type_name=elements_token.type.name,
                        at=elements_token.location,
                    ),
                )

            rbracket = context.next_token()
            if rbracket.type != TokenType.RBRACKET:
                raise FatalError(
                    ExpectedClosingBracketAfterIndexError(
                        token_type_name=rbracket.type.name,
                        at=token.location,
                    ),
                )

            if elements_token.type == TokenType.INTEGER:
                # Simple integer array access
                assert isinstance(elements_token.value, int)
                chain.append(IndexAccessor(elements_token.value))
                continue

            # Variable index access
            assert elements_token.type == TokenType.IDENTIFIER
            assert isinstance(elements_token.value, str)
            index_var = context.scope.lookup(elements_token.value)
            if index_var is None or not isinstance(index_var, Variable):
                raise FatalError(
                    UnknownIndexVariableError(
                        name=elements_token.value,
                        at=token.location,
                    ),
                )

            chain.append(IndexAccessor(index_var))
            continue

        if accessor_token.type == TokenType.DOT:
            context.advance_token()  # Consume DOT
            field_token = context.next_token()
            if field_token.type != TokenType.IDENTIFIER:
                raise FatalError(
                    FieldAccessorIsNotIdentifierError(
                        token_type_name=field_token.type.name,
                        at=field_token.location,
                    ),
                )
            chain.append(FieldAccessor(field_token.text))
            continue
        break

    return AccessorExprSpec(
        base=variable,
        chain=chain,
        is_reference=is_reference,
        token=spec_token,
    )
