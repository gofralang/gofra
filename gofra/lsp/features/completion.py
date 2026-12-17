"""Completion support of a Gofra document."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from gofra.lsp.features.keywords_docs import KEYWORD_DOCS
from gofra.lsp.features.lookup import collect_symbols, find_enclosing_function
from gofra.lsp.protocol import (
    COMPLETION_KIND_CLASS,
    COMPLETION_KIND_CONSTANT,
    COMPLETION_KIND_FUNCTION,
    COMPLETION_KIND_KEYWORD,
    COMPLETION_KIND_STRUCT,
    COMPLETION_KIND_VARIABLE,
)
from libgofra.lexer.keywords import WORD_TO_KEYWORD

if TYPE_CHECKING:
    from gofra.lsp.documents import Document
    from gofra.lsp.positions import Position
    from libgofra.hir.module import Module


def completion(
    module: Module | None,
    document: Document,
    position: Position,
) -> list[dict[str, object]]:
    """Get the completion items that are available at the given position."""
    items: list[dict[str, object]] = [
        _item(keyword, COMPLETION_KIND_KEYWORD, "keyword", KEYWORD_DOCS.get(keyword))
        for keyword in sorted(WORD_TO_KEYWORD)
        if not keyword.startswith("#")
    ]

    print("[gofra-lsp]", module, file=sys.stderr, flush=True)

    if module:
        # There is problems if there is any errors with file so no module exists
        items.extend(
            _item(symbol.name, _completion_kind(symbol.kind), symbol.detail)
            for symbol in collect_symbols(module, document)
        )

        function = find_enclosing_function(module, document, position)
        if function is not None:
            items.extend(
                _item(name, COMPLETION_KIND_VARIABLE, f"{variable.type} {name}")
                for name, variable in function.variables.items()
            )

    return items


def _item(
    label: str,
    kind: int,
    detail: str,
    documentation: str | None = None,
) -> dict[str, object]:
    """Build a completion item."""
    item = {"label": label, "kind": kind, "detail": detail}
    if documentation:
        item["documentation"] = {"kind": "markdown", "value": documentation}
    return item


def _completion_kind(kind: str) -> int:
    """Get the protocol completion kind of the given symbol kind."""
    match kind:
        case "function":
            return COMPLETION_KIND_FUNCTION
        case "constant":
            return COMPLETION_KIND_CONSTANT
        case "struct":
            return COMPLETION_KIND_STRUCT
        case "union":
            return COMPLETION_KIND_CLASS
        case "type":
            return COMPLETION_KIND_CLASS
        case _:
            return COMPLETION_KIND_VARIABLE
