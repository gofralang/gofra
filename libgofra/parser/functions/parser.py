"""Parser for function definitions in Gofra language.

Functions is an block like:
{inline|extern...} func function_name[signature_types,...] return_type

For example:
```
func my_func[] void ... end
inline func do_something[int, int] int ... end
extern func puts[*char[]] int
```

Extern functions cannot have a body so they do not have `end` block (assuming that - does not have any body block).
"""

from dataclasses import dataclass

from libgofra.diagnostics import FatalError
from libgofra.hir.function import (
    FunctionAttributes,
    FunctionInlineAttribute,
    FunctionParameter,
    Visibility,
)
from libgofra.lexer import Token
from libgofra.lexer.keywords import Keyword
from libgofra.lexer.tokens import TokenType
from libgofra.parser._context import ParserContext
from libgofra.parser.errors.wildcard_cannot_be_used_as_symbol_name import (
    WildcardCannotBeUsedAsSymbolNameError,
)
from libgofra.parser.type_parser import consume_concrete_function_signature
from libgofra.types import Type

from .errors import (
    ParserExpectedFunctionAfterFunctionModifiersError,
    ParserExpectedFunctionKeywordError,
    ParserFunctionIsBothInlineAndExternalError,
    ParserFunctionModifierReappliedError,
)


@dataclass
class FunctionHeaderDefinition:
    at: Token
    name: str
    parameters: list[FunctionParameter]
    return_type: Type

    attrs: FunctionAttributes


def consume_function_definition(
    context: ParserContext,
    token: Token,
) -> FunctionHeaderDefinition:
    token, attrs = consume_function_attributes(context, token)
    function_name, parameters, return_type = consume_concrete_function_signature(
        context,
        token,
    )

    if function_name == "_":
        raise FatalError(
            WildcardCannotBeUsedAsSymbolNameError(at=token.location),
        )

    return FunctionHeaderDefinition(
        token,
        function_name,
        parameters,
        return_type,
        attrs,
    )


def consume_function_attributes(
    context: ParserContext,
    token: Token,
) -> tuple[Token, FunctionAttributes]:
    """Consume parser context assuming given token is last popped, and it is a function modifier (or base function).

    Accepts `inline`, `extern`, `function` keywords as tokens.
    Returns the last token (function name) and a tuple of flags (is_inline, is_extern).
    """
    # Function modifier parsing must be started from modifier or start
    assert token.type == TokenType.KEYWORD
    assert token.value in (
        Keyword.FUNCTION,
        Keyword.ATTR_FUNC_INLINE,
        Keyword.ATTR_FUNC_EXTERN,
        Keyword.ATTR_PUBLIC,
        Keyword.ATTR_FUNC_NO_RETURN,
        Keyword.ATTR_FUNC_NAKED,
        Keyword.ATTR_FUNC_NO_MANGLE,
    ), token.value

    attrs = FunctionAttributes()

    next_token = token
    while next_token:
        if next_token.type != TokenType.KEYWORD:
            raise FatalError(
                ParserExpectedFunctionKeywordError(at=next_token.location),
            )

        match next_token.value:
            case Keyword.ATTR_FUNC_INLINE:
                if attrs.inline == FunctionInlineAttribute.ALWAYS:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                attrs.inline = FunctionInlineAttribute.ALWAYS
            case Keyword.ATTR_FUNC_EXTERN:
                if attrs.external:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                attrs.external = True

                # Peek of external name symbol

                if context.peek_token().type == TokenType.LBRACKET:
                    context.advance_token()
                    context.expect_token(TokenType.STRING)
                    name = context.next_token()
                    assert isinstance(name.value, str)
                    attrs.external_name = name.value
                    context.expect_token(TokenType.RBRACKET)
                    context.advance_token()
            case Keyword.FUNCTION:
                break
            case Keyword.ATTR_PUBLIC:
                if attrs.visibility == Visibility.PUBLIC:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                attrs.visibility = Visibility.PUBLIC
            case Keyword.ATTR_FUNC_NO_RETURN:
                if attrs.no_return:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                attrs.no_return = True
            case Keyword.ATTR_FUNC_NO_MANGLE:
                if not attrs.mangle:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                attrs.mangle = False
            case Keyword.ATTR_FUNC_NAKED:
                if attrs.naked:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                attrs.naked = True
            case _:
                raise FatalError(
                    ParserExpectedFunctionKeywordError(at=next_token.location),
                )

        if attrs.external and attrs.inline == FunctionInlineAttribute.ALWAYS:
            raise FatalError(
                ParserFunctionIsBothInlineAndExternalError(
                    at=next_token.location,
                ),
            )

        next_token = context.next_token()

    if next_token.type != TokenType.KEYWORD or next_token.value != Keyword.FUNCTION:
        raise FatalError(
            ParserExpectedFunctionAfterFunctionModifiersError(
                at=token.location,
            ),
        )

    return (next_token, attrs)
