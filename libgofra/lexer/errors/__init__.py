"""Diagnostics that the lexer may report (user-facing ones)."""

from .characters import (
    EmptyCharacterLiteralError,
    ExcessiveCharacterLengthError,
    UnclosedCharacterQuoteError,
)
from .io import IOFileDoesNotExistsError, IOFileNotAnFileError, IOFileNotAnTextFileError
from .numbers import AmbiguousHexadecimalAlphabetError, InvalidNumberLiteralError
from .strings import InvalidEscapeSequenceError, UnclosedStringQuoteError
from .tokens import UnknownPreprocessorDirectiveError, UnknownSymbolError

__all__ = [
    "AmbiguousHexadecimalAlphabetError",
    "EmptyCharacterLiteralError",
    "ExcessiveCharacterLengthError",
    "IOFileDoesNotExistsError",
    "IOFileNotAnFileError",
    "IOFileNotAnTextFileError",
    "InvalidEscapeSequenceError",
    "InvalidNumberLiteralError",
    "UnclosedCharacterQuoteError",
    "UnclosedStringQuoteError",
    "UnknownPreprocessorDirectiveError",
    "UnknownSymbolError",
]
