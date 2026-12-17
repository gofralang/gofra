"""Go to definition support of a Gofra document."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from gofra.lsp.documents import path_to_uri
from gofra.lsp.features.lookup import (
    KIND_FUNCTION,
    collect_symbols,
    find_enclosing_function,
    find_symbol,
    identifier_at,
)
from gofra.lsp.positions import location_to_range
from libgofra.lexer.tokens import TokenLocation

if TYPE_CHECKING:
    from pathlib import Path

    from gofra.lsp.documents import Document
    from gofra.lsp.positions import Position
    from libgofra.hir.module import Module


def definition(
    module: Module,
    document: Document,
    position: Position,
) -> list[dict[str, object]] | None:
    """Get the location of the definition of the symbol under the given position."""
    name = identifier_at(document, position)
    if name is None:
        return None

    location = _definition_location(module, document, name, position)
    if location is None or location.filepath is None:
        return None

    lines = _source_lines(location, document)
    return [
        {
            "uri": _uri_of(location, document),
            "range": location_to_range(location, lines, length=len(name)).to_lsp(),
        },
    ]


def _definition_location(
    module: Module,
    document: Document,
    name: str,
    position: Position,
) -> TokenLocation | None:
    function = find_enclosing_function(
        module,
        document,
        position,
        local_declarations_only=True,  # lines of included files must not match
    )
    if function is not None:
        variable = function.variables.get(name)
        if variable is not None:
            return variable.defined_at

    symbol = find_symbol(
        collect_symbols(
            module,
            document,
            document_only=False,
        ),  # include `#include`d files
        name,
    )
    if symbol is None or symbol.location is None:
        return None

    if symbol.kind == KIND_FUNCTION:
        return _function_name_location(symbol.location, name, document)
    return symbol.location


def _function_name_location(
    location: TokenLocation,
    name: str,
    document: Document,
) -> TokenLocation:
    """Move a function location from its leading keyword (`pub`/`func`) onto its name."""
    lines = _source_lines(location, document)
    if location.line_number >= len(lines):
        return location

    # The name is the identifier directly followed by the parameter list `[`
    pattern = re.compile(rf"\b{re.escape(name)}\b(?=\s*\[)")
    match = pattern.search(lines[location.line_number], location.col_number)
    if match is None:
        return location

    shift_by = match.start() - location.col_number
    return TokenLocation(
        line_number=location.line_number,
        col_number=location.col_number + shift_by,
        filepath=location.filepath,
        source=location.source,
    )


def _same_file(a: Path, b: Path) -> bool:
    return a == b or a.resolve() == b.resolve()


def _uri_of(location: TokenLocation, document: Document) -> str:
    assert location.filepath is not None
    if _same_file(location.filepath, document.path):
        return document.uri  # keep the exact URI the client uses
    return path_to_uri(location.filepath)


def _source_lines(location: TokenLocation, document: Document) -> list[str]:
    """Get lines of the file where the location points (opened document or file on disk)."""
    if location.filepath is None:
        return []
    if _same_file(location.filepath, document.path):
        return document.lines
    try:
        return location.filepath.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
