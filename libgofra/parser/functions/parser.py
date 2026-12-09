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
from libgofra.hir.function import FunctionParameter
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
class FunctionHeaderQualifiers:
    is_inline: bool
    is_extern: bool
    is_public: bool
    is_no_return: bool
    is_naked: bool
    is_no_mangle: bool


@dataclass
class FunctionHeaderDefinition:
    at: Token
    name: str
    parameters: list[FunctionParameter]
    return_type: Type

    qualifiers: FunctionHeaderQualifiers


def consume_function_definition(
    context: ParserContext,
    token: Token,
) -> FunctionHeaderDefinition:
    token, qualifiers = consume_function_qualifiers(context, token)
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
        qualifiers,
    )


def consume_function_qualifiers(
    context: ParserContext,
    token: Token,
) -> tuple[Token, FunctionHeaderQualifiers]:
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
        Keyword.ATTR_FUNC_PUBLIC,
        Keyword.ATTR_FUNC_NO_RETURN,
        Keyword.ATTR_FUNC_NAKED,
        Keyword.ATTR_FUNC_NO_MANGLE,
    ), token.value

    qualifiers = FunctionHeaderQualifiers(
        is_inline=False,
        is_extern=False,
        is_public=False,
        is_no_return=False,
        is_naked=False,
        is_no_mangle=False,
    )

    next_token = token
    while next_token:
        if next_token.type != TokenType.KEYWORD:
            raise FatalError(
                ParserExpectedFunctionKeywordError(at=next_token.location),
            )

        match next_token.value:
            case Keyword.ATTR_FUNC_INLINE:
                if qualifiers.is_inline:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                qualifiers.is_inline = True
            case Keyword.ATTR_FUNC_EXTERN:
                if qualifiers.is_extern:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                qualifiers.is_extern = True
            case Keyword.FUNCTION:
                break
            case Keyword.ATTR_FUNC_PUBLIC:
                if qualifiers.is_public:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                qualifiers.is_public = True
            case Keyword.ATTR_FUNC_NO_RETURN:
                if qualifiers.is_no_return:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                qualifiers.is_no_return = True
            case Keyword.ATTR_FUNC_NO_MANGLE:
                if qualifiers.is_no_mangle:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                qualifiers.is_no_mangle = True
            case Keyword.ATTR_FUNC_NAKED:
                if qualifiers.is_naked:
                    raise FatalError(
                        ParserFunctionModifierReappliedError(
                            at=next_token.location,
                        ),
                    )
                qualifiers.is_naked = True
            case _:
                raise FatalError(
                    ParserExpectedFunctionKeywordError(at=next_token.location),
                )

        if qualifiers.is_extern and qualifiers.is_inline:
            raise FatalError(
                ParserFunctionIsBothInlineAndExternalError(
                    at=next_token.location,
                ),
            )

        if qualifiers.is_inline and qualifiers.is_no_return:
            ...  # Warning/error?

        next_token = context.next_token()

    if next_token.type != TokenType.KEYWORD or next_token.value != Keyword.FUNCTION:
        raise FatalError(
            ParserExpectedFunctionAfterFunctionModifiersError(
                at=token.location,
            ),
        )

    return (next_token, qualifiers)
