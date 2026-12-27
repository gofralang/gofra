from __future__ import annotations

from typing import TYPE_CHECKING

from libgofra.diagnostics.fatal import FatalError
from libgofra.lexer.keywords import PreprocessorKeyword
from libgofra.lexer.tokens import Token, TokenType

from ._state import PreprocessorState
from .conditions import (
    close_conditional_block,
    resolve_conditional_block_open_from_token,
    resolve_elifdef_branch_from_token,
    resolve_else_branch_from_token,
)
from .conditions.errors import UnclosedConditionalBlock
from .include import resolve_include_from_token_into_state
from .macros.preprocessor import (
    consume_macro_definition_from_token,
    consume_macro_undefine_from_token,
    try_resolve_and_expand_macro_reference_from_token,
)

if TYPE_CHECKING:
    from collections.abc import Generator, Iterable
    from pathlib import Path

    from libgofra.preprocessor.macros import MacrosRegistry


def preprocess_file(
    path: Path,
    lexer: Generator[Token],
    include_search_paths: Iterable[Path],
    macros: MacrosRegistry,
) -> tuple[Generator[Token], list[Path]]:
    """Preprocess given lexer token stream by resolving includes, CTE/macros.

    Simply, wraps an lexer into another `lexer` and preprocess on the fly.

    :returns: Tuple of (token stream, tracked included paths). The path list
        is a live list of the preprocessor state: its first element is the
        root path, transitive `#include` paths are appended as the token
        stream is consumed (so read it after the stream is exhausted).
    """
    state = PreprocessorState(
        path=path,
        lexer=lexer,
        macros=macros,
        include_search_paths=include_search_paths,
    )
    return _preprocess_tokens(state), state.already_included_paths


def _preprocess_tokens(state: PreprocessorState) -> Generator[Token]:
    for token in state.tokenizer:
        # Conditional directives are tracked unconditionally (also inside skipped
        # branches) so nested blocks stay balanced for later `#elifdef`/`#else`
        if token.type == TokenType.KEYWORD:
            match token.value:
                case (
                    PreprocessorKeyword.IF_DEFINED | PreprocessorKeyword.IF_NOT_DEFINED
                ):
                    resolve_conditional_block_open_from_token(token, state)
                    continue
                case PreprocessorKeyword.ELIF:
                    resolve_elifdef_branch_from_token(token, state)
                    continue
                case PreprocessorKeyword.ELSE:
                    resolve_else_branch_from_token(token, state)
                    continue
                case PreprocessorKeyword.END_IF:
                    # We dont yield preprocessor endif as preprocessor will resolve it by itself via conditional block resolver
                    close_conditional_block(state)
                    continue
                case _:
                    pass

        # Skipped branch tokens never reach output and must not trigger any
        # side effects (`#include`, `#define`, macro expansion)
        if not state.emitting:
            continue

        match token:
            case Token(type=TokenType.KEYWORD, value=PreprocessorKeyword.INCLUDE):
                resolve_include_from_token_into_state(token, state)
            case Token(type=TokenType.KEYWORD, value=PreprocessorKeyword.DEFINE):
                consume_macro_definition_from_token(token, state)
            case Token(type=TokenType.KEYWORD, value=PreprocessorKeyword.UNDEFINE):
                consume_macro_undefine_from_token(token, state)
            case Token(type=TokenType.IDENTIFIER):
                if try_resolve_and_expand_macro_reference_from_token(token, state):
                    continue
                yield token
            case Token(type=TokenType.EOL):
                # EOL is usable only by preprocessor, so we drop that
                pass
            case _:
                yield token

    if state.conditional_stack:
        raise FatalError(
            UnclosedConditionalBlock(
                conditional_token=state.conditional_stack[0].opening_token,
            ),
        )
