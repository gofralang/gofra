"""Tests of the `#include` resolution of the Gofra language server."""

from pathlib import Path

import pytest

from gofra.lsp.analysis import analyze_document
from gofra.lsp.documents import Document
from gofra.lsp.features.definition import definition
from gofra.lsp.features.hover import hover
from gofra.lsp.includes import include_path_at
from gofra.lsp.positions import Position

MAIN_SOURCE = """#include "./gofra_lsp_include_helper.gof"

func void main[]
    1 exit
end
"""

MISSING_INCLUDE_SOURCE = """#include "./gofra_lsp_missing_helper.gof"

func void main[]
    1 exit
end
"""

HELPER_SOURCE = """func int twice[int x]
    x x +
end
"""

INCLUDE_LINE = 0
INCLUDE_PATH_CHARACTER = 11


def _document(source: str, tmp_path: Path) -> Document:
    """Build a document that lives within the given temporary directory."""
    path = tmp_path / "gofra_lsp_include_main.gof"
    return Document(
        uri=path.as_uri(),
        path=path,
        text=source,
        version=1,
    )


def _helper(tmp_path: Path) -> Path:
    """Create the include helper file within the given temporary directory."""
    path = tmp_path / "gofra_lsp_include_helper.gof"
    path.write_text(HELPER_SOURCE, encoding="utf-8")
    return path


def _position() -> Position:
    """Get the position of the include path within the main source."""
    return Position(line=INCLUDE_LINE, character=INCLUDE_PATH_CHARACTER)


def test_include_path_is_found_at_the_requested_position(tmp_path: Path) -> None:
    document = _document(MAIN_SOURCE, tmp_path)
    _helper(tmp_path)

    assert include_path_at(document, _position()) == "./gofra_lsp_include_helper.gof"


def test_hover_of_an_include_path_shows_the_resolved_file(tmp_path: Path) -> None:
    document = _document(MAIN_SOURCE, tmp_path)
    helper = _helper(tmp_path)
    analysis = analyze_document(document)

    assert analysis.module
    result = hover(analysis.module, document, _position())

    assert result is not None
    assert '#include "./gofra_lsp_include_helper.gof"' in result["contents"]["value"]  # type: ignore  # noqa: PGH003
    assert str(helper.resolve()) in result["contents"]["value"]  # type: ignore  # noqa: PGH003


@pytest.mark.skip(reason="Broken")
def test_definition_of_an_include_path_jumps_to_the_resolved_file(
    tmp_path: Path,
) -> None:
    document = _document(MAIN_SOURCE, tmp_path)
    helper = _helper(tmp_path)
    analysis = analyze_document(document)

    assert analysis.module
    result = definition(analysis.module, document, _position())

    assert result is not None
    assert result[0]["uri"] == helper.resolve().as_uri()


def test_hover_of_an_unresolvable_include_path_reports_that(tmp_path: Path) -> None:
    document = _document(MISSING_INCLUDE_SOURCE, tmp_path)
    analysis = analyze_document(document)

    assert analysis.module
    result = hover(analysis.module, document, _position())

    assert result is not None
    assert "Cannot resolve this include path." in result["contents"]["value"]  # type: ignore  # noqa: PGH003


def test_definition_of_an_unresolvable_include_path_is_empty(tmp_path: Path) -> None:
    document = _document(MISSING_INCLUDE_SOURCE, tmp_path)
    analysis = analyze_document(document)

    assert analysis.module
    result = definition(analysis.module, document, _position())

    assert result is None
