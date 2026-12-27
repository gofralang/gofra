"""Corpus checks of the formatter over the whole repository `.gof` sources.

For every source file in `tests/`, `examples/` and `lib/` the formatter must:

- be idempotent: formatting an already formatted output changes nothing;
- preserve the token stream: the formatted source tokenizes into the same
  tokens (type, value and text) and the same comment texts;
- preserve parse-critical whitespace adjacency (`&`, `*`): their glued or
  separated classification encodes meaning (address-of vs bitwise-and,
  pointer prefix vs multiplication) and must not flip.
"""

from pathlib import Path

import pytest

from libgofra.formatter import format_source
from libgofra.lexer.lexer import tokenize_from_raw
from libgofra.lexer.tokens import Token, TokenType

_REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
_CORPUS_DIRECTORIES = ("tests", "examples", "lib")

# Token types whose whitespace adjacency encodes meaning for the parser
_ADJACENCY_SEMANTIC_TOKEN_TYPES = frozenset(
    {
        TokenType.AMPERSAND,
        TokenType.STAR,
    },
)


def _corpus_files() -> list[Path]:
    files: list[Path] = []
    for directory in _CORPUS_DIRECTORIES:
        files.extend(sorted((_REPOSITORY_ROOT / directory).rglob("*.gof")))
    return files


def _content_tokens(source: str, *, emit_comments: bool) -> list[Token]:
    return [
        token
        for token in tokenize_from_raw(
            "cli",
            source.split("\n"),
            emit_comments=emit_comments,
        )
        if token.type not in (TokenType.EOL, TokenType.EOF)
    ]


def _token_signature(token: Token) -> tuple:
    adjacency = (
        token.has_trailing_whitespace
        if token.type in _ADJACENCY_SEMANTIC_TOKEN_TYPES
        else None
    )
    return (token.type, token.value, token.text, adjacency)


@pytest.mark.parametrize("path", _corpus_files(), ids=str)
def test_formatter_is_idempotent(path: Path) -> None:
    formatted = format_source(path.read_text(encoding="UTF-8"), path=path)
    assert format_source(formatted, path=path) == formatted


@pytest.mark.parametrize("path", _corpus_files(), ids=str)
def test_formatter_preserves_tokens(path: Path) -> None:
    source = path.read_text(encoding="UTF-8")
    formatted = format_source(source, path=path)

    assert [
        _token_signature(token)
        for token in _content_tokens(source, emit_comments=False)
    ] == [
        _token_signature(token)
        for token in _content_tokens(formatted, emit_comments=False)
    ]

    assert [
        token.text.rstrip()
        for token in _content_tokens(source, emit_comments=True)
        if token.type == TokenType.COMMENT
    ] == [
        token.text.rstrip()
        for token in _content_tokens(formatted, emit_comments=True)
        if token.type == TokenType.COMMENT
    ]
