from pathlib import Path

from libgofra.lexer.io import open_source_file_line_stream
from libgofra.lexer.lexer import tokenize_from_raw
from libgofra.lexer.tokens import TokenLocation
from libgofra.preprocessor.macros.registry import registry_from_raw_definitions
from libgofra.preprocessor.preprocessor import preprocess_file


def _preprocess(root: Path) -> list[Path]:
    """Preprocess a root file and return the tracked included paths list."""
    macros = registry_from_raw_definitions(
        location=TokenLocation.cli(),
        definitions={},
    )
    lines = open_source_file_line_stream(root)
    lexer = tokenize_from_raw(root, lines)

    tokens, included_paths = preprocess_file(
        root,
        lexer,
        include_search_paths=[],
        macros=macros,
    )
    # The list is live: it is fully populated after the stream is exhausted
    list(tokens)
    return included_paths


def test_root_path_is_tracked_first(tmp_path: Path) -> None:
    root = tmp_path / "main.gof"
    root.write_text("// just a comment\n", encoding="UTF-8")

    included_paths = _preprocess(root)

    assert included_paths == [root.resolve(strict=False)]


def test_included_path_is_tracked(tmp_path: Path) -> None:
    root = tmp_path / "main.gof"
    root.write_text('#include "dep.gof"\n', encoding="UTF-8")
    dep = tmp_path / "dep.gof"
    dep.write_text("// TODO: inside dep\n", encoding="UTF-8")

    included_paths = _preprocess(root)

    assert len(included_paths) == 2
    assert included_paths[0] == root.resolve(strict=False)
    assert included_paths[1].name == "dep.gof"


def test_includes_are_tracked_transitively(tmp_path: Path) -> None:
    root = tmp_path / "main.gof"
    root.write_text('#include "dep.gof"\n', encoding="UTF-8")
    dep = tmp_path / "dep.gof"
    dep.write_text('#include "dep2.gof"\n', encoding="UTF-8")
    dep2 = tmp_path / "dep2.gof"
    dep2.write_text("// deep include\n", encoding="UTF-8")

    included_paths = _preprocess(root)

    assert [path.name for path in included_paths] == [
        "main.gof",
        "dep.gof",
        "dep2.gof",
    ]


def test_repeated_include_is_tracked_once(tmp_path: Path) -> None:
    root = tmp_path / "main.gof"
    root.write_text(
        '#include "dep.gof"\n#include "dep.gof"\n',
        encoding="UTF-8",
    )
    dep = tmp_path / "dep.gof"
    dep.write_text("// shared dep\n", encoding="UTF-8")

    included_paths = _preprocess(root)

    assert len(included_paths) == 2
