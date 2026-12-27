"""Canonical spacing rules between adjacent tokens of a single line.

Most tokens in Gofra source are separated by a single space, but some
adjacencies are meaningful or conventional:

- `&x` (glued) is an address-of accessor, `& x` (separated) is a bitwise-and
  operator (see `libgofra.parser`);
- `*void` (glued) is a pointer type prefix, `a * b` (separated) is an
  arithmetic multiplication;
- `a.b` field access and `0..n` ranges are glued;
- bracket-like groups (`[...]`, `{...}`, `(...)`) are glued to the name they
  follow and to their inner content (`func void main[]`, `struct Foo{T}`);
- `,`, `;`, `:` and closing brackets are glued to the preceding token.

Adjacency-sensitive tokens (`&`, `*`) keep their original glued/separated
classification: the classification encodes meaning (address-of vs bitwise-and,
pointer prefix vs multiplication), so the formatter must not flip it.
"""

from libgofra.lexer.tokens import Token, TokenType
from libgofra.parser.operators import IDENTIFIER_TO_OPERATOR_TYPE

# Tokens that are glued to the preceding token (no space before them)
_GLUED_BEFORE_TOKEN_TYPES: frozenset[TokenType] = frozenset(
    {
        TokenType.DOT,
        TokenType.DOT_DOT,
        TokenType.COMMA,
        TokenType.SEMICOLON,
        TokenType.COLON,
        TokenType.RBRACKET,
        TokenType.RCURLY,
        TokenType.RPAREN,
    },
)

# Tokens that open a bracket-like group
_OPENING_TOKEN_TYPES: frozenset[TokenType] = frozenset(
    {
        TokenType.LBRACKET,
        TokenType.LCURLY,
        TokenType.LPAREN,
    },
)

# Tokens that close a bracket-like group
_CLOSING_TOKEN_TYPES: frozenset[TokenType] = frozenset(
    {
        TokenType.RBRACKET,
        TokenType.RCURLY,
        TokenType.RPAREN,
    },
)

# Tokens glued to the following token while keeping their separation
# (address-of `&x`, pointer type prefix `*int`)
_ADJACENCY_SENSITIVE_TOKEN_TYPES: frozenset[TokenType] = frozenset(
    {
        TokenType.AMPERSAND,
        TokenType.STAR,
    },
)


def separator_between(previous: Token, current: Token) -> str:
    """Return the canonical whitespace between two adjacent tokens of one line.

    The result is either an empty string (glued) or a single space.
    """
    # Punctuation and closing brackets are glued to the preceding token
    if current.type in _GLUED_BEFORE_TOKEN_TYPES:
        return ""

    # Inner content of a bracket-like group is glued to the opening token
    if previous.type in _OPENING_TOKEN_TYPES:
        return ""

    # An opening bracket is glued to a name-like identifier it follows
    # (e.g `main[]`, `Foo{T}`) or to a closing bracket (e.g `a[i][j]`)
    if current.type in _OPENING_TOKEN_TYPES:
        if _is_name_like_identifier(previous) or previous.type in _CLOSING_TOKEN_TYPES:
            return ""
        return " "

    # Adjacency-sensitive operators keep their original classification
    if previous.type in _ADJACENCY_SENSITIVE_TOKEN_TYPES:
        return "" if not previous.has_trailing_whitespace else " "

    # Field access and ranges are glued to the following token
    if previous.type in (TokenType.DOT, TokenType.DOT_DOT):
        return ""

    # Everything else (operands of the stack machine, keywords, literals,
    # operator spellings) is separated by a single space
    return " "


def _is_name_like_identifier(token: Token) -> bool:
    """Check that token is an identifier that is not an operator spelling.

    Operator spellings (`+`, `!<`, `println`, ...) are lexed as identifiers,
    but an opening bracket after them must be separated (`a + [1, 2]`).
    """
    return (
        token.type == TokenType.IDENTIFIER
        and token.text not in IDENTIFIER_TO_OPERATOR_TYPE
    )
