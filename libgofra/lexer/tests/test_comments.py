from libgofra.lexer.lexer import tokenize_from_raw
from libgofra.lexer.tokens import Token, TokenType


def _content_tokens(tokens: list[Token]) -> list[Token]:
    """Drop EOL/EOF marker tokens from a token stream."""
    return [
        token for token in tokens if token.type not in (TokenType.EOL, TokenType.EOF)
    ]


def test_comments_are_skipped_by_default() -> None:
    tokens = _content_tokens(
        list(tokenize_from_raw("cli", lines=["x // some comment"])),
    )
    assert [token.type for token in tokens] == [TokenType.IDENTIFIER]


def test_comments_emitted_in_comment_aware_mode() -> None:
    tokens = _content_tokens(
        list(
            tokenize_from_raw(
                "cli",
                lines=["x // some comment"],
                emit_comments=True,
            ),
        ),
    )
    assert [token.type for token in tokens] == [
        TokenType.IDENTIFIER,
        TokenType.COMMENT,
    ]
    assert tokens[1].text == "// some comment"


def test_comment_only_line_is_emitted() -> None:
    tokens = _content_tokens(
        list(tokenize_from_raw("cli", lines=["// hello"], emit_comments=True)),
    )
    assert len(tokens) == 1
    assert tokens[0].type == TokenType.COMMENT
    assert tokens[0].text == "// hello"
    assert tokens[0].location.col_number == 0


def test_comment_location_tracks_indentation() -> None:
    tokens = _content_tokens(
        list(tokenize_from_raw("cli", lines=["    // indented"], emit_comments=True)),
    )
    assert tokens[0].location.col_number == 4


def test_comment_after_code_keeps_line() -> None:
    tokens = _content_tokens(
        list(tokenize_from_raw("cli", lines=["a 1 + // sum"], emit_comments=True)),
    )
    assert [token.type for token in tokens] == [
        TokenType.IDENTIFIER,
        TokenType.INTEGER,
        TokenType.IDENTIFIER,
        TokenType.COMMENT,
    ]


def test_multiline_comments_are_separate_tokens() -> None:
    tokens = _content_tokens(
        list(
            tokenize_from_raw(
                "cli",
                lines=["// first", "// second"],
                emit_comments=True,
            ),
        ),
    )
    assert [token.text for token in tokens] == ["// first", "// second"]
