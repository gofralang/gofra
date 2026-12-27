"""Layout engine of the Gofra source formatter.

The formatter preserves the original line structure of the source (minimal
diff): a token that started on a new line in the source starts on a new line
in the output too. What is normalized:

- indentation of every line, driven by a block stack of `func`/`struct`/
  `enum`/`union`/`if`/`while`/`for` ... `end` keywords (with `else`/`do`
  aligned to the parent block) and bracket-like groups (`[...]`, `{...}`,
  `(...)`) that span multiple lines;
- spacing between tokens of a line (see `spacing.py`);
- runs of blank lines (collapsed to `FormatterConfig.max_consecutive_blank_lines`);
- trailing whitespace of lines and the final newline of the file.

Comments are preserved: own-line comments keep their line (indented to the
current block), trailing comments stay trailing. Preprocessor directive lines
(`#include`, `#define`, ...) are copied verbatim, as the preprocessor treats
them as raw text.

`extern func` declarations and `type X func ...` aliases do not have an `end`
block, so a `func` keyword following `extern`/`type` does not open one.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from libgofra.formatter.config import FormatterConfig
from libgofra.formatter.spacing import separator_between
from libgofra.lexer.keywords import Keyword, PreprocessorKeyword
from libgofra.lexer.lexer import tokenize_from_raw
from libgofra.lexer.tokens import Token, TokenType

if TYPE_CHECKING:
    from pathlib import Path

# Keywords that open an indented block closed by `end`
_BLOCK_OPENING_KEYWORDS: frozenset[Keyword] = frozenset(
    {
        Keyword.FUNCTION,
        Keyword.STRUCT,
        Keyword.UNION,
        Keyword.ENUM,
        Keyword.IF,
        Keyword.WHILE,
        Keyword.FOR,
    },
)

# Keyword that closes an indented block
_BLOCK_CLOSING_KEYWORDS: frozenset[Keyword] = frozenset(
    {
        Keyword.END,
    },
)

# Keywords that align with the parent block instead of the current depth:
# `else` continues an `if` block, `do` opens a `while`/`for` body
_PARENT_ALIGNED_KEYWORDS: frozenset[Keyword] = frozenset(
    {
        Keyword.ELSE,
        Keyword.DO,
    },
)

# Bracket-like tokens that open/close an indented group when they span
# multiple lines (single-line groups are depth-neutral)
_BRACKET_OPENING_TOKEN_TYPES: frozenset[TokenType] = frozenset(
    {
        TokenType.LBRACKET,
        TokenType.LCURLY,
        TokenType.LPAREN,
    },
)

_BRACKET_CLOSING_TOKEN_TYPES: frozenset[TokenType] = frozenset(
    {
        TokenType.RBRACKET,
        TokenType.RCURLY,
        TokenType.RPAREN,
    },
)


@dataclass
class _LayoutState:
    """Mutable layout state carried between lines of a single source file."""

    # Current indentation depth (in block levels)
    depth: int = 0

    # Set by `extern`/`type` keywords: the next `func` keyword is a declaration
    # (or a function type alias) and does not open a block
    suppresses_func_block: bool = False

    # Amount of consecutive blank lines seen so far
    blank_run: int = 0


def format_source(
    source: str,
    *,
    path: Path | None = None,
    config: FormatterConfig | None = None,
) -> str:
    """Format Gofra source code into the canonical layout.

    :param source: Raw source code of a single Gofra file.
    :param path: Source file path (attached to token locations and diagnostics).
    :param config: Formatter configuration (defaults are used when not given).
    :returns: Formatted source code with exactly one trailing newline
        (an empty string when the source has no content).
    """
    resolved_config = config if config is not None else FormatterConfig()
    lines = _split_source_lines(source)

    if path is None:
        tokenizer = tokenize_from_raw("cli", lines, emit_comments=True)
    else:
        tokenizer = tokenize_from_raw(path, lines, emit_comments=True)

    state = _LayoutState()
    output_lines: list[str] = []
    current_line: list[Token] = []

    for token in tokenizer:
        if token.type == TokenType.EOF:
            break
        if token.type == TokenType.EOL:
            formatted = _format_line(current_line, lines, state, resolved_config)
            if formatted is not None:
                output_lines.append(formatted)
            current_line = []
            continue
        current_line.append(token)

    if current_line:  # pragma: no cover  # tokenizer always ends lines with EOL
        formatted = _format_line(current_line, lines, state, resolved_config)
        if formatted is not None:
            output_lines.append(formatted)

    while output_lines and output_lines[-1] == "":
        output_lines.pop()

    if not output_lines:
        return ""
    return "\n".join(output_lines) + "\n"


def _format_line(
    items: list[Token],
    lines: list[str],
    state: _LayoutState,
    config: FormatterConfig,
) -> str | None:
    """Format a single source line into its canonical representation.

    :returns: Formatted line, an empty string for a kept blank line, or None
        when the line must be omitted (an excess blank line).
    """
    if not items:
        state.blank_run += 1
        if state.blank_run > config.max_consecutive_blank_lines:
            return None
        return ""

    state.blank_run = 0

    # Preprocessor directive lines are copied verbatim
    if _is_preprocessor_directive(items[0]):
        state.suppresses_func_block = False
        return lines[items[0].location.line_number].rstrip()

    first_code_token = next(
        (item for item in items if item.type != TokenType.COMMENT),
        None,
    )

    line_depth = state.depth
    if first_code_token is not None:
        keyword = _keyword_of(first_code_token)
        closes_block = (
            keyword is not None
            and keyword in _BLOCK_CLOSING_KEYWORDS | _PARENT_ALIGNED_KEYWORDS
        ) or first_code_token.type in _BRACKET_CLOSING_TOKEN_TYPES
        if closes_block:
            # `end`/`else`/`do`/closing brackets belong to the parent block indentation
            line_depth = state.depth - 1

    indent = " " * max(line_depth, 0) * config.indent_width

    parts: list[str] = []
    previous: Token | None = None
    for item in items:
        if item.type == TokenType.COMMENT:
            comment = item.text.rstrip()
            parts.append(comment if previous is None else f" {comment}")
            continue

        if previous is not None:
            parts.append(separator_between(previous, item))
        parts.append(item.text)
        _update_state(item, state)
        previous = item

    # Directive suppressor flags do not leak across lines
    state.suppresses_func_block = False
    return indent + "".join(parts)


def _update_state(item: Token, state: _LayoutState) -> None:
    """Update block depth and directive flags after emitting a token."""
    if item.type in _BRACKET_OPENING_TOKEN_TYPES:
        state.depth += 1
        return
    if item.type in _BRACKET_CLOSING_TOKEN_TYPES:
        state.depth = max(state.depth - 1, 0)
        return

    keyword = _keyword_of(item)
    if keyword is None:
        return

    if keyword in (Keyword.ATTR_FUNC_EXTERN, Keyword.TYPE_DEFINE):
        # `extern func ...` declarations and `type X func ...` aliases have no body
        state.suppresses_func_block = True
        return

    if keyword == Keyword.FUNCTION:
        if state.suppresses_func_block:
            state.suppresses_func_block = False
        else:
            state.depth += 1
        return

    if keyword in _BLOCK_OPENING_KEYWORDS:
        state.depth += 1
    elif keyword in _BLOCK_CLOSING_KEYWORDS:
        state.depth = max(state.depth - 1, 0)


def _keyword_of(token: Token) -> Keyword | None:
    """Extract the language keyword of a token (preprocessor keywords excluded)."""
    if token.type == TokenType.KEYWORD and isinstance(token.value, Keyword):
        return token.value
    return None


def _is_preprocessor_directive(token: Token) -> bool:
    """Check that token is a preprocessor directive keyword (e.g `#include`)."""
    if token.type != TokenType.KEYWORD:
        return False
    return isinstance(token.value, PreprocessorKeyword)


def _split_source_lines(source: str) -> list[str]:
    """Split source code into lines the same way the lexer consumes them."""
    normalized = source.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines
