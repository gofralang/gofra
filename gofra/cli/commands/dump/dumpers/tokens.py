from __future__ import annotations

import sys
from typing import TYPE_CHECKING, NoReturn

from libgofra.lexer import tokenize_from_raw
from libgofra.lexer.io import open_source_file_line_stream

if TYPE_CHECKING:
    from gofra.cli.commands.build.arguments import BuildArguments


def escape_token_text(text: str) -> str:
    """Escape token text into a single printable line."""
    return (
        text.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def cli_dump_tokens(args: BuildArguments) -> NoReturn:
    """Dump the raw token stream of the source file, one token per line."""
    lines = open_source_file_line_stream(args.source_filepath)
    for token in tokenize_from_raw(args.source_filepath, lines):
        location = token.location
        print(
            int(token.type),
            f"{location.line_number + 1}:{location.col_number + 1}",
            int(token.has_leading_whitespace),
            int(token.has_trailing_whitespace),
            escape_token_text(token.text),
        )
    return sys.exit(0)
