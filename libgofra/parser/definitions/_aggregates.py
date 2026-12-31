from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.hir.function import Function
from libgofra.lexer import Keyword, TokenType
from libgofra.lexer.tokens import Token, TokenLocation
from libgofra.parser._context import ParserContext
from libgofra.parser.definitions.function import parse_function_definition
from libgofra.parser.errors.wildcard_cannot_be_used_as_symbol_name import (
    WildcardCannotBeUsedAsSymbolNameError,
)
from libgofra.parser.scope import Scope
from libgofra.parser.type_parser import parse_concrete_type_from_tokenizer
from libgofra.types import Type
from libgofra.types.composite import StructureType, UnionType


@dataclass(frozen=True, slots=True)
class AggregateMemberNameIsNotIdentifierError(DiagnosticSpec):
    code = "aggregate-member-name-is-not-identifier"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return f"expected field/member name as identifier, got '{self.token_type_name}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "not an identifier", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("field and member names must be identifiers",)

    def help(self) -> str | None:
        return "use an identifier as the field/member name"


@dataclass(frozen=True, slots=True)
class AggregateNameAlreadyTakenError(DiagnosticSpec):
    code = "aggregate-name-already-taken"

    name: str
    defined_at: TokenLocation

    def message(self) -> str:
        return f"aggregate name '{self.name}' is already taken by another definition"

    def labels(self) -> Sequence[Label]:
        return (Label(self.defined_at, "redefinition here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("aggregate names must be unique within their scope",)

    def help(self) -> str | None:
        return "rename the aggregate, or remove the previous definition"


def parse_aggregate_method_definition(context: ParserContext, token: Token) -> Function:
    scope = Scope(parent=context.scope)
    aggregate_ctx = ParserContext(
        tokens=context.tokens,
        scope=scope,
        module=context.module,
        config=context.config,
        diagnostics=context.diagnostics,
        on_import_request=context.on_import_request,
    )
    parse_function_definition(aggregate_ctx, token)
    assert scope.functions, "No function were declared"
    assert len(scope.functions) == 1
    return next(iter(scope.functions.values()))


def parse_aggregate_definition_members(
    context: ParserContext,
    aggregate: StructureType | UnionType,
) -> tuple[list[tuple[str, Type]], list[Function], bool]:
    members = []
    methods = []
    references_self = False
    while token := context.next_token():
        if token.type == TokenType.KEYWORD and token.value == Keyword.END:
            break

        if token.type == TokenType.KEYWORD and token.value == Keyword.FUNCTION:
            method = parse_aggregate_method_definition(context, token)
            methods.append(method)
            continue

        field_name_token = token
        if field_name_token.type != TokenType.IDENTIFIER:
            raise FatalError(
                AggregateMemberNameIsNotIdentifierError(
                    token_type_name=field_name_token.type.name,
                    at=field_name_token.location,
                ),
            )

        member_name = field_name_token.text
        member_type = parse_concrete_type_from_tokenizer(context)
        if id(member_type) == id(aggregate):
            references_self = True

        members.append((member_name, member_type))
    return members, methods, references_self


def validate_aggregate_name_redefinition(
    scope: ParserContext,
    name: str,
    defined_at: TokenLocation,
) -> None:
    if name == "_":
        raise FatalError(
            WildcardCannotBeUsedAsSymbolNameError(at=defined_at),
        )

    if scope.scope.lookup(name):
        raise FatalError(
            AggregateNameAlreadyTakenError(
                name=name,
                defined_at=defined_at,
            ),
        )
