"""Conditions system for definitions in preprocessor."""

from __future__ import annotations

from typing import TYPE_CHECKING

from libgofra.diagnostics.fatal import FatalError
from libgofra.lexer.keywords import PreprocessorKeyword
from libgofra.lexer.tokens import Token, TokenType
from libgofra.preprocessor._state import ConditionalBlock

from .errors import ConditionalNoMacroName, StrayConditionalBranch

if TYPE_CHECKING:
    from libgofra.preprocessor._state import PreprocessorState
    from libgofra.preprocessor.macros.macro import Macro


def resolve_conditional_block_open_from_token(
    token: Token,
    state: PreprocessorState,
) -> None:
    """Handle `#ifdef`/`#ifndef`: evaluate condition and push a block onto the stack."""
    match token:
        case Token(type=TokenType.KEYWORD, value=PreprocessorKeyword.IF_DEFINED):
            condition_met = _is_macro_defined_from_token(token, state)
        case Token(type=TokenType.KEYWORD, value=PreprocessorKeyword.IF_NOT_DEFINED):
            condition_met = not _is_macro_defined_from_token(token, state)
        case _:
            msg = "Expected resolve conditional block to receive an known preprocessor keyword token"
            raise AssertionError(msg)

    state.conditional_stack.append(
        ConditionalBlock(
            opening_token=token,
            active=condition_met,
            taken=condition_met,
        ),
    )


def resolve_elifdef_branch_from_token(token: Token, state: PreprocessorState) -> None:
    """Handle `#elifdef NAME`: take this branch only if previous ones were skipped."""
    block = _peek_current_conditional_block(token, state)
    condition_met = not block.taken and _is_macro_defined_from_token(token, state)

    block.active = condition_met
    block.taken = block.taken or condition_met


def resolve_else_branch_from_token(token: Token, state: PreprocessorState) -> None:
    """Handle `#else`: take this branch only if no previous branch was taken."""
    block = _peek_current_conditional_block(token, state)

    block.active = not block.taken
    block.taken = True


def close_conditional_block(state: PreprocessorState) -> None:
    """Close the innermost open conditional block on `#endif`.

    A stray `#endif` without any open block is silently ignored for backwards
    compatibility with sources predating this stack-driven resolver.
    """
    if state.conditional_stack:
        state.conditional_stack.pop()


def _is_macro_defined_from_token(token: Token, state: PreprocessorState) -> bool:
    macro = _consume_macro_name_from_token(token, state)
    return macro is not None


def _peek_current_conditional_block(
    token: Token,
    state: PreprocessorState,
) -> ConditionalBlock:
    if not state.conditional_stack:
        raise FatalError(StrayConditionalBranch(branch_token=token))
    return state.conditional_stack[-1]


def _consume_macro_name_from_token(
    token: Token,
    state: PreprocessorState,
) -> Macro | None:
    macro_name = next(state.tokenizer, None)
    if not macro_name:
        raise FatalError(ConditionalNoMacroName(conditional_token=token))
    if macro_name.type != TokenType.IDENTIFIER:
        raise ValueError(macro_name)
    assert isinstance(macro_name.value, str)
    return state.macros.get(macro_name.value)
