"""Hover information of a Gofra document."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from gofra.lsp.features.keywords_docs import KEYWORD_DOCS
from gofra.lsp.features.lookup import (
    SymbolInfo,
    collect_symbols,
    find_enclosing_function,
    find_symbol,
    identifier_at,
)
from gofra.lsp.includes import include_path_at, resolve_include
from libgofra.types._base import Type

if TYPE_CHECKING:
    from gofra.lsp.documents import Document
    from gofra.lsp.positions import Position
    from libgofra.hir.function import Function
    from libgofra.hir.module import Module
    from libgofra.hir.operator import Operator

#: Kind of the markup content that is used to show the hover information.
MARKUP_KIND_MARKDOWN: Final = "markdown"


def hover(
    module: Module | None,
    document: Document,
    position: Position,
) -> dict[str, object] | None:
    """Get the hover information for the place under the given position."""
    include_path = include_path_at(document, position)
    if include_path is not None:
        return _hover_content_for_include(document, include_path)

    name = identifier_at(document, position)
    if name is None:
        return None

    keyword_doc = KEYWORD_DOCS.get(name)
    if keyword_doc is not None:
        return _markdown_content(keyword_doc)

    if module is None:
        return None

    function = find_enclosing_function(module, document, position)

    symbol = _find_local_symbol(function, name)
    if symbol is None:
        symbol = find_symbol(
            collect_symbols(module, document, document_only=False),
            name,
        )

    if symbol is not None:
        return _hover_content(symbol.detail, symbol.kind)

    expression_type = _expression_type(function, name, position.line)
    if expression_type is not None:
        return _hover_content(f"{expression_type} (expression)", "variable")

    return None


def _markdown_content(text: str) -> dict[str, object]:
    return {"contents": {"kind": MARKUP_KIND_MARKDOWN, "value": text}}


def _find_local_symbol(
    function: Function | None,
    name: str,
) -> SymbolInfo | None:
    """Find a local variable or a parameter with the given name."""
    if function is None:
        return None

    variable = function.variables.get(name)
    if variable is not None:
        return SymbolInfo(
            name=name,
            kind="variable",
            detail=f"{variable.type} {name}",
            location=variable.defined_at,
        )

    parameter = function.parameter_map.get(name)
    if parameter is not None:
        return SymbolInfo(
            name=name,
            kind="parameter",
            detail=f"{parameter.type} {name}",
            location=function.defined_at,
        )

    return None


def _hover_content_for_include(
    document: Document,
    include_path: str,
) -> dict[str, object]:
    """Build the hover content out of the resolved include path."""
    resolved = resolve_include(document, include_path)
    value = f'```gofra\n#include "{include_path}"\n```'
    if resolved is None:
        value += "\n\nCannot resolve this include path."
    else:
        value += f"\n\nResolves to: `{resolved}`"

    return {
        "contents": {
            "kind": MARKUP_KIND_MARKDOWN,
            "value": value,
        },
    }


def _expression_type(
    function: Function | None,
    name: str,
    line: int,
) -> Type | None:
    """Get the type of the value that is produced by the given expression."""
    operator = _find_operator(function, name, line)
    if operator is None:
        return None

    meta = operator.tc_meta
    if meta is None or not isinstance(meta, Type):
        return None

    return meta


def _find_operator(
    function: Function | None,
    name: str,
    line: int,
) -> Operator | None:
    """Find the operator that is produced by the given identifier."""
    if function is None:
        return None

    for operator in function.operators:
        token = operator.token
        if token.text != name:
            continue
        if token.location.line_number != line:
            continue
        return operator

    return None


def _hover_content(detail: str, kind: str) -> dict[str, object]:
    """Build the hover content out of the given symbol details."""
    del kind

    return {
        "contents": {
            "kind": MARKUP_KIND_MARKDOWN,
            "value": f"```gofra\n{detail}\n```",
        },
    }
