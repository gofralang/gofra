from pathlib import Path

from libgofra.features.feature import Feature
from libgofra.frontend.modules.loader import ImportRequest
from libgofra.frontend.modules.request import ImportedName
from libgofra.lexer import Keyword, Token, TokenType
from libgofra.parser._context import ParserContext

"""
from std import println as println
import std as std
"""


def parse_import_declaration(context: ParserContext, token: Token) -> None:
    if diagnostic := context.config.features.check_is_enabled(
        Feature.MODULES,
        at=token.location,
    ):
        context.report(diagnostic)

    requested_import_path = _consume_import_raw_path_from_token(context, token)
    if requested_import_path.resolve(strict=False) == context.path:
        msg = f"Tried to import self at {context.path}"
        raise ValueError(msg)
    request = ImportRequest(
        path=requested_import_path,
        at=token.location,
        alias=None,
        names=(),
    )

    # `as` expected
    peeked = context.peek_token()
    if peeked.type == TokenType.KEYWORD and peeked.value == Keyword.AS:
        context.advance_token()  # consume `as`
        as_name_token = context.next_token()
        assert isinstance(as_name_token.value, str)
        assert as_name_token.type in (TokenType.IDENTIFIER, TokenType.STRING)
        request.alias = as_name_token.value

    if peeked.type == TokenType.KEYWORD and peeked.value == Keyword.MODULE_IMPORT:
        context.advance_token()  # consume `import`
        context.expect_token(TokenType.IDENTIFIER)
        import_symbol_request_token = context.next_token()
        request.names = (
            ImportedName(name=import_symbol_request_token.text, alias=None),
        )

    context.on_import_request(context, request)


def _consume_import_raw_path_from_token(
    context: ParserContext,
    include_token: Token,
) -> Path:
    """Consume include path from `include` construction."""
    assert include_token.type == TokenType.KEYWORD
    assert include_token.value in (Keyword.MODULE_IMPORT, Keyword.MODULE_FROM)

    import_token = context.next_token()
    if not import_token:
        msg = "no import name"
        raise ValueError(msg)
    if import_token.type not in (TokenType.STRING, TokenType.IDENTIFIER):
        msg = f"import not a string or identifier at {import_token.location}"
        raise ValueError(msg)

    include_path_raw = import_token.value
    assert isinstance(include_path_raw, str)
    return Path(include_path_raw)
