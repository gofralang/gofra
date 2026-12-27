from libgofra.formatter import format_source


def test_glued_address_of_is_preserved() -> None:
    assert format_source("&x 1 + !<\n") == "&x 1 + !<\n"


def test_separated_ampersand_is_bitwise_and() -> None:
    assert format_source("a&b\n") == "a &b\n"  # glued: still an address-of
    assert format_source("a & b\n") == "a & b\n"  # separated: bitwise-and


def test_glued_pointer_prefix_is_preserved() -> None:
    assert format_source("var sb *StringBuilder;\n") == "var sb *StringBuilder;\n"
    assert format_source("typecast *void\n") == "typecast *void\n"
    assert format_source("f[*void dest, *void src]\n") == "f[*void dest, *void src]\n"


def test_separated_star_is_multiplication() -> None:
    assert format_source("a * b\n") == "a * b\n"
    assert format_source("64%4096*\n") == "64 % 4096 *\n"


def test_field_access_is_glued() -> None:
    assert format_source("request . io_rx_buffer\n") == "request.io_rx_buffer\n"
    assert format_source("a.b\n") == "a.b\n"


def test_range_qualifier_is_glued() -> None:
    assert format_source("for i in 0 .. n do\nend\n") == "for i in 0..n do\nend\n"


def test_comma_is_glued_before_and_spaced_after() -> None:
    assert format_source("f[a,b]\n") == "f[a, b]\n"
    assert format_source("Array{T = int,N = 4}\n") == "Array{T = int, N = 4}\n"


def test_semicolon_is_glued_to_preceding_token() -> None:
    assert format_source("var a = 0 ;\n") == "var a = 0;\n"


def test_brackets_are_glued_to_names_and_content() -> None:
    assert format_source("func void main [ ]\nend\n") == "func void main[]\nend\n"
    assert format_source("a [ i ]\n") == "a[i]\n"
    assert format_source("a[i][j]\n") == "a[i][j]\n"
    assert format_source("*char[ ]\n") == "*char[]\n"


def test_array_literal_after_assignment_is_spaced() -> None:
    assert format_source("var x = [ 3,2,3,4 ]\n") == "var x = [3, 2, 3, 4]\n"


def test_operator_before_bracket_is_spaced() -> None:
    assert format_source("a + [1,2]\n") == "a + [1, 2]\n"


def test_multiple_spaces_collapse_to_one() -> None:
    assert format_source("x    1    +\n") == "x 1 +\n"


def test_trailing_comment_is_single_spaced() -> None:
    assert format_source("x 1 +    // sum\n") == "x 1 + // sum\n"


def test_own_line_comment_is_reindented_but_kept_verbatim() -> None:
    # Own-line comments keep their text, indentation is normalized
    assert format_source("  // banner\n") == "// banner\n"
    assert format_source("func void main[]\n  // inner\nend\n") == (
        "func void main[]\n    // inner\nend\n"
    )
