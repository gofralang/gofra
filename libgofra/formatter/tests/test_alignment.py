from libgofra.formatter import FormatterConfig, format_source


def test_consecutive_assignments_are_aligned() -> None:
    source = (
        "const WHITE Color = {r = -1, g = -1}\n"
        "const BLACK Color = {r = 0, g = 0}\n"
        "const RAYWHITE Color = {r = -11, g = -11}\n"
        "const RED Color = {r = -26, g = 41}\n"
    )
    assert format_source(source) == (
        "const WHITE Color    = {r = -1, g = -1}\n"
        "const BLACK Color    = {r = 0, g = 0}\n"
        "const RAYWHITE Color = {r = -11, g = -11}\n"
        "const RED Color      = {r = -26, g = 41}\n"
    )


def test_blank_line_breaks_alignment_run() -> None:
    source = "const A = 1\nconst BBBB = 2\n\nconst C = 3\n"
    assert format_source(source) == ("const A    = 1\nconst BBBB = 2\n\nconst C = 3\n")


def test_comment_line_does_not_break_alignment_run() -> None:
    source = "const A = 1\n// note\nconst BBBB = 2\n"
    assert format_source(source) == "const A    = 1\n// note\nconst BBBB = 2\n"


def test_non_assigning_line_breaks_alignment_run() -> None:
    source = "const A = 1\nx 1 + !<\nconst BBBB = 2\n"
    assert format_source(source) == source


def test_single_assignment_line_is_not_padded() -> None:
    assert format_source("const A VeryLongName = 1\n") == ("const A VeryLongName = 1\n")


def test_comparison_operator_is_not_an_alignment_target() -> None:
    source = "a b ==\nc d !=\n"
    assert format_source(source) == source


def test_multiline_literal_fields_are_aligned() -> None:
    source = "var g Outer = Outer{\na = 1,\nb = 2,\n}\n"
    assert format_source(source) == (
        "var g Outer = Outer{\n    a       = 1,\n    b       = 2,\n}\n"
    )


def test_alignment_respects_max_column() -> None:
    source = "const A = 1\nconst BBBB = 2\n"
    config = FormatterConfig(max_alignment_column=10)
    assert format_source(source, config=config) == source


def test_alignment_can_be_disabled() -> None:
    source = "const A = 1\nconst BBBB = 2\n"
    config = FormatterConfig(align_consecutive_assignments=False)
    assert format_source(source, config=config) == source


def test_alignment_is_idempotent() -> None:
    source = "const A = 1\nconst BBBB = 2\n"
    once = format_source(source)
    assert format_source(once) == once


def test_indented_assignments_are_aligned() -> None:
    source = "func void main[]\nvar a = 0;\nvar bbb = 1;\nend\n"
    assert format_source(source) == (
        "func void main[]\n    var a   = 0;\n    var bbb = 1;\nend\n"
    )
