from collections.abc import Generator, Iterable
from pathlib import Path

from libgofra.lexer import tokenize_from_raw
from libgofra.lexer.io import open_source_file_line_stream
from libgofra.lexer.tokens import Token
from libgofra.preprocessor import preprocess_file
from libgofra.preprocessor.macros.registry import MacrosRegistry


def tokenize_and_preprocess(
    filepath: Path,
    include_paths: Iterable[Path],
    macros: MacrosRegistry,
    *,
    source_lines: Iterable[str] | None = None,
) -> tuple[Generator[Token], list[Path]]:
    """Lex and preprocess a source file into a token stream.

    :returns: Tuple of (token stream, tracked included paths); see
        `preprocess_file` for the included paths list semantics.
    """
    lines = (
        open_source_file_line_stream(filepath) if source_lines is None else source_lines
    )
    lexer = tokenize_from_raw(filepath, lines=lines)
    return preprocess_file(filepath, lexer, include_paths, macros)
