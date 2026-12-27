from collections.abc import Sequence
from pathlib import Path

from libgofra.hir.module import Module
from libgofra.linter.config import LintConfig
from libgofra.linter.context import LintContext
from libgofra.linter.diagnostics import LintDiagnostic, LintLevel
from libgofra.linter.rules.todo_comment import TodoCommentRule


def _run(
    source: str,
    tmp_path: Path,
    config: LintConfig | None = None,
    *,
    included_sources: Sequence[str] = (),
) -> list[LintDiagnostic]:
    path = tmp_path / "main.gof"
    path.write_text(source, encoding="UTF-8")

    module = Module(path=path)
    for index, included_source in enumerate(included_sources):
        dep_path = tmp_path / f"dep{index}.gof"
        dep_path.write_text(included_source, encoding="UTF-8")
        module.included_paths.append(dep_path)

    context = LintContext(module=module, config=config or LintConfig())
    return list(TodoCommentRule().check(module, context))


def test_todo_comment_is_reported(tmp_path: Path) -> None:
    diags = _run("// TODO: fix this\nfunc void main[]\nend\n", tmp_path)

    assert len(diags) == 1
    assert diags[0].rule_id == "todo-comment"
    assert "TODO" in diags[0].message
    assert diags[0].at is not None
    assert diags[0].at.line_number == 0


def test_fixme_and_hack_markers_are_reported(tmp_path: Path) -> None:
    diags = _run("// FIXME: broken\n// HACK: workaround\n", tmp_path)

    assert len(diags) == 2


def test_trailing_comment_marker_is_reported(tmp_path: Path) -> None:
    diags = _run("x 1 + // TODO: later\n", tmp_path)

    assert len(diags) == 1


def test_marker_inside_string_is_not_reported(tmp_path: Path) -> None:
    diags = _run('"TODO: not a comment"\n', tmp_path)

    assert diags == []


def test_lowercase_and_glued_markers_are_not_reported(tmp_path: Path) -> None:
    diags = _run("// todo: lowercase\n// TODOLIST glued\n", tmp_path)

    assert diags == []


def test_custom_markers_are_used(tmp_path: Path) -> None:
    config = LintConfig(todo_markers=("XXX",))
    diags = _run("// XXX: custom\n// TODO: default marker\n", tmp_path, config)

    assert len(diags) == 1
    assert "XXX" in diags[0].message


def test_empty_markers_scan_nothing(tmp_path: Path) -> None:
    config = LintConfig(todo_markers=())
    diags = _run("// TODO: nothing\n", tmp_path, config)

    assert diags == []


def test_one_diagnostic_per_comment(tmp_path: Path) -> None:
    diags = _run("// TODO FIXME both markers in one comment\n", tmp_path)

    assert len(diags) == 1


def test_rule_is_disabled_by_default() -> None:
    rule = TodoCommentRule()

    assert rule.level is LintLevel.ALLOW
    assert LintConfig().is_enabled(rule) is False
    assert (
        LintConfig(overrides={"todo-comment": LintLevel.WARN}).is_enabled(rule) is True
    )


def test_included_file_markers_are_reported(tmp_path: Path) -> None:
    diags = _run(
        "// root is clean\n",
        tmp_path,
        included_sources=["// TODO: in dep\n"],
    )

    assert len(diags) == 1
    assert "dep0.gof" in diags[0].message


def test_include_scanning_can_be_disabled(tmp_path: Path) -> None:
    config = LintConfig(todo_scan_includes=False)
    diags = _run(
        "// root is clean\n",
        tmp_path,
        config,
        included_sources=["// TODO: in dep\n"],
    )

    assert diags == []


def test_root_and_included_sources_are_both_scanned(tmp_path: Path) -> None:
    diags = _run(
        "// TODO: in root\n",
        tmp_path,
        included_sources=["// FIXME: in dep\n"],
    )

    assert len(diags) == 2
