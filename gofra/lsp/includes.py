"""Resolution of the `#include` directives of a Gofra document."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Final

from gofra.lsp.positions import Position, position_to_index
from libgofra.preprocessor.include.distribution import infer_distribution_library_paths
from libgofra.preprocessor.include.resolver import (
    try_resolve_and_find_real_include_path,
)

if TYPE_CHECKING:
    from gofra.lsp.documents import Document

#: Matches an `#include` directive that carries a quoted path.
INCLUDE_PATTERN: Final = re.compile(r'^\s*#include\s+"(?P<path>[^"]*)"')


def include_paths(document: Document) -> list[Path]:
    """Get the include paths that are used to resolve the includes of a document."""
    paths: list[Path] = []

    parent = document.path.parent
    if str(parent):
        paths.append(parent)

    paths.extend(infer_distribution_library_paths())
    return paths


def include_path_at(document: Document, position: Position) -> str | None:
    """Get the raw include path that the given position points at."""
    lines = document.text.splitlines()
    if position.line < 0 or position.line >= len(lines):
        return None

    line = lines[position.line]
    index = position_to_index(position, lines)
    if not 0 <= index <= len(line):
        return None

    match = INCLUDE_PATTERN.match(line)
    if match is None:
        return None

    path = match.group("path")
    start = match.start("path")
    end = start + len(path)
    if not start <= index < end:
        return None

    return path


def resolve_include(document: Document, path: str) -> Path | None:
    """Resolve the requested include path into a real file."""
    return try_resolve_and_find_real_include_path(
        Path(path),
        current_path=document.path,
        search_paths=include_paths(document),
    )
