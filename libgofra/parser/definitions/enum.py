from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.hir.module import Module
from libgofra.hir.operator import OperatorType
from libgofra.lexer.keywords import Keyword
from libgofra.lexer.tokens import TokenLocation, TokenType
from libgofra.parser._context import ParserContext
from libgofra.parser.errors.wildcard_cannot_be_used_as_symbol_name import (
    WildcardCannotBeUsedAsSymbolNameError,
)
from libgofra.parser.variable_accessor import FieldAccessorIsNotIdentifierError
from libgofra.types.primitive.enums import EnumType
from libgofra.types.primitive.integers import I64Type


@dataclass(frozen=True, slots=True)
class EnumNameAlreadyDefinedError(DiagnosticSpec):
    code = "enum-name-already-defined"

    name: str
    at: TokenLocation

    def message(self) -> str:
        return f"enum '{self.name}' is already defined"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "redefinition here", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("enum names must be unique within their scope",)

    def help(self) -> str | None:
        return "rename the enum, or remove the previous definition"


@dataclass(frozen=True, slots=True)
class EnumVariantNameIsNotIdentifierError(DiagnosticSpec):
    code = "enum-variant-name-is-not-identifier"

    token_type_name: str
    at: TokenLocation

    def message(self) -> str:
        return f"expected enum variant name as identifier, got '{self.token_type_name}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "not an identifier", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("enum variant names must be identifiers",)

    def help(self) -> str | None:
        return "use an identifier as the enum variant name"


@dataclass(frozen=True, slots=True)
class EnumHasNoVariantsError(DiagnosticSpec):
    code = "enum-has-no-variants"

    name: str
    at: TokenLocation

    def message(self) -> str:
        return f"enum '{self.name}' has no variants"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "empty enum definition", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("an enum must declare at least one variant",)

    def help(self) -> str | None:
        return "add at least one variant to the enum"


@dataclass(frozen=True, slots=True)
class UnknownEnumVariantError(DiagnosticSpec):
    code = "unknown-enum-variant"

    variant: str
    enum_name: str
    at: TokenLocation

    def message(self) -> str:
        return f"enum '{self.enum_name}' has no variant '{self.variant}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, f"unknown variant '{self.variant}'", primary=True),)

    def notes(self) -> Sequence[str]:
        return (f"enum: {self.enum_name}",)

    def help(self) -> str | None:
        return "check the variant name, or declare it in the enum"


@dataclass(frozen=True, slots=True)
class ExpectedEnumValueError(DiagnosticSpec):
    code = "expected-enum-value"

    at: TokenLocation

    def message(self) -> str:
        return "expected an integer value for the enum"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "not an integer value", primary=True),)

    def notes(self) -> Sequence[str]:
        return ("enum values must be integers or integer constants",)

    def help(self) -> str | None:
        return "use an integer literal or an integer constant"


def parse_enum_definition(context: ParserContext) -> None:
    """Parse and define an enum type."""
    context.expect_token(TokenType.IDENTIFIER)
    name_token = context.next_token()

    if name_token.text == "_":
        raise FatalError(
            WildcardCannotBeUsedAsSymbolNameError(at=name_token.location),
        )

    if context.scope.lookup(name_token.text) is not None:
        raise FatalError(
            EnumNameAlreadyDefinedError(
                name=name_token.text,
                at=name_token.location,
            ),
        )

    # Enum is always i64; underlying types are intentionally not supported.
    underlying_type = I64Type()

    # Collect variants.
    variants: dict[str, int] = {}
    current_value = 0

    while True:
        token = context.next_token()
        if token.type == TokenType.KEYWORD and token.value == Keyword.END:
            break

        if token.type != TokenType.IDENTIFIER:
            raise FatalError(
                EnumVariantNameIsNotIdentifierError(
                    token_type_name=token.type.name,
                    at=token.location,
                ),
            )

        variant_name = token.text
        if variant_name == "_":
            raise FatalError(
                WildcardCannotBeUsedAsSymbolNameError(at=token.location),
            )

        # Optional explicit value.
        peeked_value = context.peek_token()
        if peeked_value.type == TokenType.ASSIGNMENT:
            context.advance_token()
            current_value = _parse_enum_value(context)
        elif peeked_value.type == TokenType.INTEGER:
            value_token = context.next_token()
            assert isinstance(value_token.value, int)
            current_value = value_token.value
        elif peeked_value.type == TokenType.IDENTIFIER:
            held = context.scope.lookup(peeked_value.text)
            if held is not None and getattr(held, "is_constant", False):
                initial_value = getattr(held, "initial_value", None)
                if initial_value is not None and hasattr(initial_value, "value"):
                    context.advance_token()
                    current_value = initial_value.value

        variants[variant_name] = current_value
        current_value += 1

    if not variants:
        raise FatalError(
            EnumHasNoVariantsError(
                name=name_token.text,
                at=name_token.location,
            ),
        )

    enum_type = EnumType(
        name=name_token.text,
        underlying_type=underlying_type,
        variants=variants,
    )
    context.scope.declare_type(name_token.text, enum_type)


def try_parse_enum_variant_accessor_expr(
    context: ParserContext,
    token: object,
) -> bool:
    # Accept either a Token-like object or a token text carrier.
    token_text = getattr(token, "text", None)
    if not isinstance(token_text, str):
        return False

    # TODO(@kirillzhosul): Force refactor this with proper name resolution
    holder = context.scope.lookup(token_text)
    if isinstance(holder, Module):
        if context.peek_token().type != TokenType.DOT:
            return False

        name_token = context.peek_token(1)
        if name_token.type != TokenType.IDENTIFIER:
            raise FatalError(
                FieldAccessorIsNotIdentifierError(
                    at=name_token.location,
                    token_type_name=name_token.type.name,
                ),
            )

        module = holder

        holder = module.types.get(name_token.text)
        if holder is None or not isinstance(holder, EnumType):
            return False

        context.advance_token()
        context.advance_token()
        token = name_token

    if not isinstance(holder, EnumType):
        return False

    # Need at least EnumName.Variant form.
    if context.peek_token().type != TokenType.DOT:
        return False

    context.advance_token()  # consume DOT
    variant_token = context.next_token()
    if variant_token.type != TokenType.IDENTIFIER:
        raise FatalError(
            EnumVariantNameIsNotIdentifierError(
                token_type_name=variant_token.type.name,
                at=variant_token.location,
            ),
        )

    if variant_token.text not in holder.variants:
        raise FatalError(
            UnknownEnumVariantError(
                variant=variant_token.text,
                enum_name=holder.name,
                at=variant_token.location,
            ),
        )

    context.push_new_operator(
        type=OperatorType.PUSH_INTEGER,
        token=variant_token,
        operand=holder.variants[variant_token.text],
    )
    return True


def _parse_enum_value(context: ParserContext) -> int:
    if context.peek_token().type == TokenType.INTEGER:
        value_token = context.next_token()
        assert isinstance(value_token.value, int)
        return value_token.value

    if context.peek_token().type == TokenType.IDENTIFIER:
        held = context.scope.lookup(context.peek_token().text)
        if held is not None and getattr(held, "is_constant", False):
            initial_value = getattr(held, "initial_value", None)
            if initial_value is not None and hasattr(initial_value, "value"):
                context.next_token()
                return initial_value.value

    raise FatalError(
        ExpectedEnumValueError(at=context.peek_token().location),
    )
