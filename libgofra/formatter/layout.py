"""Layout engine of the Gofra source formatter.

The formatter preserves the original line structure of the source (minimal
diff): a token that started on a new line in the source starts on a new line
in the output too. What is normalized:

- indentation of every line, driven by a block stack of `func`/`struct`/
  `enum`/`union`/`if`/`while`/`for` ... `end` keywords (with `else`/`do`
  aligned to the parent block);
- multi-line bracket-like groups (`[...]`, `{...}`, `(...)`) are indented
  relative to the line their opening bracket is on (content one level deeper,
  closing bracket aligned with the opening line), e.g wrapped function
  signatures;
- spacing between tokens of a line (see `spacing.py`);
- runs of blank lines (collapsed to `FormatterConfig.max_consecutive_blank_lines`);
- `=` signs of consecutive assignment lines are aligned to a common column
  (see `alignment.py`);
- trailing whitespace of lines and the final newline of the file.

Comments are preserved: own-line comments keep their line (indented to the
current block), trailing comments stay trailing. Preprocessor directive lines
(`#include`, `#define`, ...) are copied verbatim, as the preprocessor treats
them as raw text.

A `func` keyword opens a block only when the line is still a
definition-qualifier prefix (start of line or after `pub`/`inline`/`extern`/
`lambda`/... keywords): `extern func` declarations, `type X func ...` aliases,
`var f func ...` annotations and struct fields like `cb func ...` are type or
declaration positions without an `end` body.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from libgofra.formatter.alignment import FormattedLine, align_lines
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

# Keywords that may precede a `func` keyword of a function definition
# (a `func` after any other token is in a type position and has no body)
_FUNCTION_QUALIFIER_KEYWORDS: frozenset[Keyword] = frozenset(
    {
        Keyword.ATTR_PUBLIC,
        Keyword.ATTR_FUNC_INLINE,
        Keyword.ATTR_FUNC_EXTERN,
        Keyword.ATTR_FUNC_NO_RETURN,
        Keyword.ATTR_FUNC_NAKED,
        Keyword.ATTR_FUNC_NO_MANGLE,
        Keyword.LAMBDA_DEF,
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

    # Current indentation depth of keyword blocks (in block levels)
    depth: int = 0

    # Stack of indentation levels of the lines where bracket-like groups
    # (`[...]`, `{...}`, `(...)`) opened; group content is indented one level
    # above the opening line and the closing bracket aligns with it
    bracket_stack: list[int] = field(default_factory=list[int])

    # Set by `extern` keyword: the `func` keyword of the declaration has no body
    suppresses_func_block: bool = False

    # True while the line is still a definition-qualifier prefix: a `func`
    # keyword opens a block only when this is true (value tokens like
    # identifiers or other keywords end the prefix, e.g `var f func ...`
    # and struct fields `cb func ...` are type positions without a body)
    func_block_allowed: bool = True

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
    formatted_lines: list[FormattedLine] = []
    current_line: list[Token] = []

    for token in tokenizer:
        if token.type == TokenType.EOF:
            break
        if token.type == TokenType.EOL:
            formatted = _format_line(current_line, lines, state, resolved_config)
            if formatted is not None:
                formatted_lines.append(formatted)
            current_line = []
            continue
        current_line.append(token)

    if current_line:  # pragma: no cover  # tokenizer always ends lines with EOL
        formatted = _format_line(current_line, lines, state, resolved_config)
        if formatted is not None:
            formatted_lines.append(formatted)

    while formatted_lines and formatted_lines[-1].text == "":
        formatted_lines.pop()

    if not formatted_lines:
        return ""
    return "\n".join(align_lines(formatted_lines, resolved_config)) + "\n"


def _format_line(
    items: list[Token],
    lines: list[str],
    state: _LayoutState,
    config: FormatterConfig,
) -> FormattedLine | None:
    """Format a single source line into its canonical representation.

    :returns: Formatted line, a blank `FormattedLine` for a kept blank line,
        or None when the line must be omitted (an excess blank line).
    """
    # Per-line definition flags: a fresh line can start a qualified definition
    state.func_block_allowed = True
    state.suppresses_func_block = False

    if not items:
        state.blank_run += 1
        if state.blank_run > config.max_consecutive_blank_lines:
            return None
        return FormattedLine(text="", comment_only=False, equals_index=None)

    state.blank_run = 0

    # Preprocessor directive lines are copied verbatim
    if _is_preprocessor_directive(items[0]):
        return FormattedLine(
            text=lines[items[0].location.line_number].rstrip(),
            comment_only=False,
            equals_index=None,
        )

    first_code_token = next(
        (item for item in items if item.type != TokenType.COMMENT),
        None,
    )

    # Lines inside a bracket-like group are indented relative to the line
    # where the group opened; otherwise by the keyword block depth
    line_depth = state.bracket_stack[-1] + 1 if state.bracket_stack else state.depth

    if first_code_token is not None:
        keyword = _keyword_of(first_code_token)
        if (
            keyword is not None
            and keyword in _BLOCK_CLOSING_KEYWORDS | _PARENT_ALIGNED_KEYWORDS
        ):
            # `end`/`else`/`do` belong to the parent block indentation
            line_depth = state.depth - 1
        elif first_code_token.type in _BRACKET_CLOSING_TOKEN_TYPES:
            # Closing brackets align with the line their group opened on
            line_depth = (
                state.bracket_stack[-1] if state.bracket_stack else state.depth - 1
            )

    indent = " " * max(line_depth, 0) * config.indent_width

    parts: list[str] = []
    previous: Token | None = None
    char_count = len(indent)
    local_bracket_depth = 0
    equals_index: int | None = None

    for item in items:
        if item.type == TokenType.COMMENT:
            comment = item.text.rstrip()
            if previous is None:
                parts.append(comment)
                char_count += len(comment)
            else:
                parts.append(f" {comment}")
                char_count += len(comment) + 1
            continue

        if previous is not None:
            separator = separator_between(previous, item)
            parts.append(separator)
            char_count += len(separator)

        if (
            equals_index is None
            and item.type == TokenType.ASSIGNMENT
            and local_bracket_depth == 0
        ):
            # First alignment candidate `=` of the line (not inside a group)
            equals_index = char_count

        if item.type in _BRACKET_OPENING_TOKEN_TYPES:
            local_bracket_depth += 1
        elif item.type in _BRACKET_CLOSING_TOKEN_TYPES:
            local_bracket_depth = max(local_bracket_depth - 1, 0)

        parts.append(item.text)
        char_count += len(item.text)
        _update_state(item, state, line_depth)
        previous = item

    return FormattedLine(
        text=indent + "".join(parts),
        comment_only=first_code_token is None,
        equals_index=equals_index,
    )


def _update_state(item: Token, state: _LayoutState, line_depth: int) -> None:
    """Update block depth, bracket stack and definition flags after a token."""
    if item.type in _BRACKET_OPENING_TOKEN_TYPES:
        state.bracket_stack.append(line_depth)
        return
    if item.type in _BRACKET_CLOSING_TOKEN_TYPES:
        if state.bracket_stack:
            state.bracket_stack.pop()
        return

    keyword = _keyword_of(item)
    if keyword is None:
        # Any value token (identifier, literal, operator spelling) ends the
        # definition-qualifier prefix of the line
        state.func_block_allowed = False
        return

    if keyword in _FUNCTION_QUALIFIER_KEYWORDS:
        # Qualifiers keep a `func` definition allowed; `extern` declarations
        # have no body
        state.func_block_allowed = True
        if keyword == Keyword.ATTR_FUNC_EXTERN:
            state.suppresses_func_block = True
        return

    if keyword == Keyword.FUNCTION:
        if state.func_block_allowed and not state.suppresses_func_block:
            state.depth += 1
        return

    # Any other keyword (`type`, `var`, `if`, ...) ends the qualifier prefix
    state.func_block_allowed = False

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
