from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import Diagnostic, DiagnosticSpec, FatalError, Label, Severity
from libgofra.lexer import Token
from libgofra.lexer.tokens import TokenLocation, TokenType
from libgofra.parser._context import ParserContext
from libgofra.types.composite.union import UnionType

from ._aggregates import (
    parse_aggregate_definition_members,
    validate_aggregate_name_redefinition,
)


@dataclass(frozen=True, slots=True)
class GenericUnionsNotSupportedError(DiagnosticSpec):
    code = "generic-unions-not-supported"

    at: TokenLocation

    def message(self) -> str:
        return "generic unions are not supported yet"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "generic union defined here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("generic union definitions are not implemented",)

    def help(self) -> str | None:
        return "remove the generic parameters from the union definition"


@dataclass(frozen=True, slots=True)
class SelfReferenceUnionError(DiagnosticSpec):
    code = "self-reference-union"

    at: TokenLocation

    def message(self) -> str:
        return "union cannot reference itself"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "self-referencing union", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("a union member cannot be the union itself",)

    def help(self) -> str | None:
        return "remove the self-reference from the union members"


@dataclass(frozen=True, slots=True)
class UnionMemberHasZeroSizeError(DiagnosticSpec):
    code = "union-member-has-zero-size"

    at: TokenLocation

    def message(self) -> str:
        return "union member has zero size"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "zero-sized union member", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("all union members must have non-zero size",)

    def help(self) -> str | None:
        return "use a member type with non-zero size, or remove the member"


@dataclass(frozen=True, slots=True)
class UnionHasNoMembersError(DiagnosticSpec):
    code = "union-has-no-members"

    at: TokenLocation

    def message(self) -> str:
        return "union has no members"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "empty union definition", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("a union must declare at least one member",)

    def help(self) -> str | None:
        return "add at least one member to the union"


@dataclass(frozen=True, slots=True)
class UnionHasZeroSizeError(DiagnosticSpec):
    code = "union-has-zero-size"

    at: TokenLocation

    def message(self) -> str:
        return "union has zero size"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "zero-sized union", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("a union must have a non-zero total size",)

    def help(self) -> str | None:
        return "ensure the union members have non-zero size"


# TODO: union attributes
@dataclass(frozen=True, slots=True)
class _UnionSpec:
    name: str
    token: Token


def parse_union_definition(context: ParserContext) -> None:
    """Parse and define union (as type) starting from name token."""
    spec = _parse_union_spec(context)
    validate_aggregate_name_redefinition(context, spec.name, spec.token.location)

    if context.peek_token().type == TokenType.LCURLY:
        raise FatalError(
            GenericUnionsNotSupportedError(at=spec.token.location),
        )

    # Forward declare this union so users may use that type in union definition
    # this must to be back-patched after parsing types
    ref = UnionType(name=spec.name, members={})
    context.scope.declare_type(spec.name, ref)

    members_flat, methods, references_self = parse_aggregate_definition_members(
        context,
        ref,
    )

    if methods:
        raise FatalError(
            Diagnostic(
                code="methods-in-union",
                severity=Severity.FATAL,
                message="Methods in unions not allowed!",
                labels=(
                    Label(
                        span=spec.token.location,
                        message="Method found here",
                        primary=True,
                    ),
                ),
            ),
        )
    if references_self:
        raise FatalError(
            SelfReferenceUnionError(at=spec.token.location),
        )

    ref.backpatch(members=dict(members_flat))

    for member_type in ref.members.values():
        if member_type.size_in_bytes == 0:
            raise FatalError(
                UnionMemberHasZeroSizeError(at=spec.token.location),
            )

    if not ref.members:
        raise FatalError(
            UnionHasNoMembersError(at=spec.token.location),
        )

    if ref.size_in_bytes <= 0:
        raise FatalError(
            UnionHasZeroSizeError(at=spec.token.location),
        )


def _parse_union_spec(scope: ParserContext) -> _UnionSpec:
    scope.expect_token(TokenType.IDENTIFIER)
    name_token = scope.next_token()

    name = name_token.text
    return _UnionSpec(name=name, token=name_token)
