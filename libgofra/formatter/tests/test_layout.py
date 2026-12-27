from libgofra.formatter import format_source


def test_already_formatted_source_is_untouched() -> None:
    source = """\
func void main[]
    "Hello, World!" println
end
"""
    assert format_source(source) == source


def test_function_body_is_indented() -> None:
    source = "func void main[]\nprintln\nend"
    assert format_source(source) == "func void main[]\n    println\nend\n"


def test_nested_control_flow_indentation() -> None:
    source = "func void main[]\nx 0 == if\nx 1 == if\na !<\nend\nelse\nb !<\nend\nend\n"
    assert format_source(source) == (
        "func void main[]\n"
        "    x 0 == if\n"
        "        x 1 == if\n"
        "            a !<\n"
        "        end\n"
        "    else\n"
        "        b !<\n"
        "    end\n"
        "end\n"
    )


def test_while_do_end_indentation() -> None:
    source = "while x 0 < do\nx 1 + !<\nend\n"
    assert format_source(source) == "while x 0 < do\n    x 1 + !<\nend\n"


def test_while_with_split_condition_indentation() -> None:
    source = "while\nx 0 <\ndo\nx 1 + !<\nend\n"
    assert format_source(source) == "while\n    x 0 <\ndo\n    x 1 + !<\nend\n"


def test_for_loop_indentation() -> None:
    source = "for i in 0..10 do\ni println\nend\n"
    assert format_source(source) == "for i in 0..10 do\n    i println\nend\n"


def test_lambda_opens_a_block() -> None:
    source = "&f lambda func int inc[int x]\nx 1 + return\nend !<\n"
    assert format_source(source) == (
        "&f lambda func int inc[int x]\n    x 1 + return\nend !<\n"
    )


def test_extern_declaration_does_not_open_a_block() -> None:
    source = "extern func void puts[*char[]] int\nfunc void main[]\nend\n"
    assert format_source(source) == source


def test_type_alias_with_func_does_not_open_a_block() -> None:
    source = "type F func int _[int x]\ntype Identity{T} T\nfunc void main[]\nend\n"
    assert format_source(source) == source


def test_struct_enum_union_indentation() -> None:
    source = "struct Point{T}\nx T\ny T\nend\nenum Color\nRED\nGREEN\nend\n"
    assert format_source(source) == (
        "struct Point{T}\n    x T\n    y T\nend\nenum Color\n    RED\n    GREEN\nend\n"
    )


def test_unbalanced_end_does_not_go_negative() -> None:
    assert format_source("end\nx\n") == "end\nx\n"


def test_multiline_aggregate_literal_is_indented() -> None:
    source = "var cam Camera3D = {\nposition = {x = 1.0},\ntarget = {y = 2.0},\n}\n"
    assert format_source(source) == (
        "var cam Camera3D = {\n    position     = {x = 1.0},\n    target       = {y = 2.0},\n}\n"
    )


def test_nested_multiline_array_literal_is_indented() -> None:
    source = "var a = [\n1,\n[\n2,\n3,\n],\n]\n"
    assert format_source(source) == (
        "var a = [\n    1,\n    [\n        2,\n        3,\n    ],\n]\n"
    )


def test_single_line_bracket_group_is_depth_neutral() -> None:
    source = "func void main[]\nvar c Color = {r = 1, g = 2}\nx\nend\n"
    assert format_source(source) == (
        "func void main[]\n    var c Color = {r = 1, g = 2}\n    x\nend\n"
    )


def test_trailing_whitespace_is_stripped() -> None:
    assert format_source("func void main[]   \n    x   \nend\n") == (
        "func void main[]\n    x\nend\n"
    )


def test_missing_final_newline_is_added() -> None:
    assert format_source("x 1 +") == "x 1 +\n"


def test_trailing_blank_lines_are_removed() -> None:
    assert format_source("x\n\n\n") == "x\n"


def test_empty_source_stays_empty() -> None:
    assert format_source("") == ""
    assert format_source("\n\n") == ""


def test_blank_line_runs_are_collapsed() -> None:
    assert format_source("a\n\n\n\nb\n") == "a\n\nb\n"


def test_single_blank_line_is_preserved() -> None:
    assert format_source("a\n\nb\n") == "a\n\nb\n"


def test_crlf_line_endings_are_normalized() -> None:
    assert format_source("func void main[]\r\nx\r\nend\r\n") == (
        "func void main[]\n    x\nend\n"
    )


def test_wrapped_function_signature_indentation() -> None:
    source = (
        "pub func int http_send_html_response[\n"
        "*NetSocket socket,\n"
        "*string status_text,\n"
        "*string body\n"
        "]\n"
        "socket body typecast int !<\n"
        "0 return\n"
        "end\n"
    )
    assert format_source(source) == (
        "pub func int http_send_html_response[\n"
        "    *NetSocket socket,\n"
        "    *string status_text,\n"
        "    *string body\n"
        "]\n"
        "    socket body typecast int !<\n"
        "    0 return\n"
        "end\n"
    )


def test_wrapped_bracket_inside_function_body() -> None:
    source = "func void main[]\nvar a = [\nint x\n]\nend\n"
    assert format_source(source) == (
        "func void main[]\n    var a = [\n        int x\n    ]\nend\n"
    )


def test_var_with_function_type_does_not_open_a_block() -> None:
    source = "func int main[]\nvar f func int _[int x]\n0 return\nend\n"
    assert format_source(source) == (
        "func int main[]\n    var f func int _[int x]\n    0 return\nend\n"
    )


def test_struct_field_with_function_type_does_not_open_a_block() -> None:
    source = (
        "struct Cb\n"
        "    on_event func int _[int x]\n"
        "end\n"
        "func int main[]\n"
        "    0 return\n"
        "end\n"
    )
    assert format_source(source) == source
