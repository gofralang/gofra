"""Unit tests for the string interpolation desugaring scanner."""

from libgofra.parser.string_interpolation import has_placeholder_segments


def test_plain_string_has_no_placeholders() -> None:
    assert not has_placeholder_segments("Hello, World!")


def test_bare_identifier_placeholder_detected() -> None:
    assert has_placeholder_segments("Hello, {name}!")


def test_adjacent_placeholders_detected() -> None:
    assert has_placeholder_segments("{a}{b}")


def test_empty_braces_are_literal() -> None:
    # `{}` never forms a placeholder (conservative compatibility rule)
    assert not has_placeholder_segments("{} empty object")


def test_expression_like_content_is_literal() -> None:
    assert not has_placeholder_segments("{x + 1}")
    assert not has_placeholder_segments("{user.name}")
    assert not has_placeholder_segments("{123}")


def test_escaped_brace_kills_placeholder() -> None:
    # `\{name}` stays literal even though `{name}` would interpolate
    assert not has_placeholder_segments(r"\{name}")


def test_json_like_content_is_literal() -> None:
    # Escaped quotes right after the brace mean data, not a placeholder
    assert not has_placeholder_segments(r'{\"a\":1,\"b\":{\"c\":2}}')


def test_unicode_identifier_placeholder() -> None:
    # Identifier characters follow the lexer rule (any alphanumeric)
    assert has_placeholder_segments("{имя}")
