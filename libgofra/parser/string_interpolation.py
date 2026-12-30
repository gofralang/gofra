r"""Desugaring of `"text {var}"` string interpolation into plain operator sequences.

A string literal whose body contains strictly-braced placeholders (`{identifier}`
with no expressions inside) is split at parse time into a linear sequence of
already-known HIR operators:

    "Hi {name}: {n}"  ==desugar==>
        call __gofra_interp_reset
        PUSH_STRING("Hi ")   call __gofra_interp_append_str
        PUSH_VARIABLE_VALUE(n) [cast] call __gofra_interp_append_<kind>
        PUSH_STRING(": ")    call __gofra_interp_append_str
        ...
        call __gofra_interp_finish   // leaves a *string descriptor on the stack

Only stock opcodes are used, so typecheck/CFG/LIR/codegen stay untouched. The
helper routines live in `runtime/interp.gof` which is loaded lazily as an
implicit dependency (like `runtime/start.gof` for entry points) the first time
a module actually uses interpolation.

Placeholder resolution rules (deliberately conservative, implicit mode):

- gated behind the `string-interpolation` feature flag (opt-in, experimental);
  with the flag disabled placeholder-shaped strings are rejected with a
  feature-not-enabled diagnostic;
- `{identifier}` (strictly a bare identifier between braces) interpolates the
  variable/constant value; name resolution follows the regular scope chain, so
  locals, parameters, globals and constants all work;
- anything else that merely looks brace-ish (`{}`, `{x + 1}`, `{user.name}`,
  `\\{escaped\\}`) is kept as literal text - this keeps data-like strings
  (e.g. embedded JSON) working unchanged; use `\\{`/`\\}` to force literal
  braces even when they would form a placeholder;
- interpolation is only available in expression positions (statement-level
  strings); literal positions (initializers, struct/array literals) reject
  placeholder-shaped content with a diagnostic instead of silently ignoring it.

The resulting descriptor is valid until the next interpolation sequence begins
(single-threaded, non-reentrant shared scratch buffer - documented limitation).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from difflib import get_close_matches
from enum import Enum, auto
from pathlib import Path
from typing import TYPE_CHECKING

from libgofra.diagnostics import DiagnosticSpec, FatalError, Label
from libgofra.features.feature import Feature
from libgofra.frontend.modules.request import ImportRequest
from libgofra.hir.literals import IntegerLiteral
from libgofra.hir.operator import FunctionCallOperand, OperatorType
from libgofra.hir.variable import Variable
from libgofra.lexer.helpers import (
    is_identifier_part_char,
    is_identifier_start_char,
    unescape_text_literal,
)
from libgofra.lexer.tokens import Token, TokenLocation, TokenType
from libgofra.parser.exceptions import ParserUnknownIdentifierError
from libgofra.types.composite.array import ArrayType
from libgofra.types.composite.pointer import PointerType
from libgofra.types.composite.slice import SliceType
from libgofra.types.composite.string import StringType
from libgofra.types.primitive.boolean import BoolType
from libgofra.types.primitive.character import CharType
from libgofra.types.primitive.floats import F32Type, F64Type
from libgofra.types.primitive.integers import I64Type, IntegerType

if TYPE_CHECKING:
    from collections.abc import Sequence

    from libgofra.parser._context import ParserContext
    from libgofra.types import Type


# Name under which `runtime/interp.gof` is attached as an implicit dependency
INTERP_DEPENDENCY_NAME = "__gofra_interp"
INTERP_MODULE_PATH = Path("runtime/interp.gof")


@dataclass(frozen=True, slots=True)
class InterpolationHelperMissingError(DiagnosticSpec):
    code = "string-interpolation-helpers-missing"

    at: TokenLocation

    def message(self) -> str:
        return "string interpolation helpers module was not found"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "interpolated string here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            f"'{INTERP_MODULE_PATH}' must be reachable through include paths",
            "this is probably an installation issue rather than a user fault",
        )

    def help(self) -> str | None:
        return "reinstall the toolchain or adjust include paths"


@dataclass(frozen=True, slots=True)
class InvalidInterpolationTargetError(DiagnosticSpec):
    code = "invalid-interpolation-target"

    name: str
    kind: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"cannot interpolate '{self.kind}' '{self.name}' - "
            "only variables and constants can be interpolated"
        )

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.at,
                f"'{{{self.name}}}' references a {self.kind}",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        return ("placeholders accept variable or constant names only",)

    def help(self) -> str | None:
        return "bind the desired value to a variable before interpolating it"


@dataclass(frozen=True, slots=True)
class UnsupportedInterpolatedTypeError(DiagnosticSpec):
    code = "unsupported-interpolated-type"

    type_name: str
    at: TokenLocation

    def message(self) -> str:
        return f"type '{self.type_name}' cannot be interpolated into a string"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "interpolated value of unsupported type", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            "supported kinds: *string / CStr-like pointers, integers, chars,",
            "bools and floats (f32/f64)",
        )

    def help(self) -> str | None:
        return (
            "convert the value to a supported kind (e.g. int_to_string) "
            "before interpolating"
        )


@dataclass(frozen=True, slots=True)
class StringInterpolationInLiteralPositionError(DiagnosticSpec):
    code = "string-interpolation-in-literal-position"

    name: str
    at: TokenLocation

    def message(self) -> str:
        return (
            f"placeholder '{{{self.name}}}' found in a literal position "
            "where interpolation is not supported"
        )

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.at,
                "string literal cannot be interpolated here",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        return (
            "interpolation works only in expression (statement) positions",
            (
                "initializers, struct/array literals and other compile-time "
                "values must be plain strings"
            ),
        )

    def help(self) -> str | None:
        return (
            "move the construction into a function body statement, or escape "
            "the braces with \\{ and \\}"
        )


@dataclass(slots=True)
class _LiteralChunk:
    """Raw (still escaped) chunk of literal source text."""

    raw: str
    start: int  # offset of the chunk inside the literal body


@dataclass(slots=True)
class _PlaceholderSegment:
    name: str
    start: int  # offset of the opening brace inside the literal body


type _Segment = _LiteralChunk | _PlaceholderSegment


def _split_literal_body(body: str) -> list[_Segment]:
    r"""Split raw string literal body into literal chunks and `{ident}` placeholders.

    Escape pairs (`\\X`) are copied atomically into surrounding literal chunks so
    that `\\{` never starts a placeholder. Anything that does not exactly match
    `{bare_identifier}` remains literal text (conservative compatibility rule).
    """
    segments: list[_Segment] = []
    lit_start = 0
    idx = 0
    length = len(body)

    while idx < length:
        char = body[idx]

        if char == "\\":
            # Consume the whole escape pair atomically (stays literal)
            idx += 2
            continue

        if char == "{":
            cursor = idx + 1
            if cursor < length and is_identifier_start_char(body[cursor]):
                end = cursor
                while end < length and is_identifier_part_char(body[end]):
                    end += 1
                if end < length and body[end] == "}":
                    if lit_start < idx:
                        segments.append(
                            _LiteralChunk(raw=body[lit_start:idx], start=lit_start),
                        )
                    segments.append(
                        _PlaceholderSegment(name=body[cursor:end], start=idx),
                    )
                    idx = end + 1
                    lit_start = idx
                    continue
            # Not a well-formed placeholder - keep everything literal
            idx += 1
            continue

        idx += 1

    if lit_start < length:
        segments.append(_LiteralChunk(raw=body[lit_start:], start=lit_start))

    return segments


def _location_inside_token(token: Token, offset_in_body: int) -> TokenLocation:
    """Approximate location of a character inside a single-line string token."""
    base = token.location
    return TokenLocation(
        line_number=base.line_number,
        col_number=base.col_number + offset_in_body + 1,
        filepath=base.filepath,
        source=base.source,
    )


def has_placeholder_segments(body: str) -> bool:
    """Whether given raw string body contains any `{identifier}` placeholder."""
    return any(
        isinstance(segment, _PlaceholderSegment)
        for segment in _split_literal_body(body)
    )


def reject_interpolation_in_literal_position(
    context: ParserContext,
    token: Token,
) -> None:
    """Report a diagnostic when a literal-position string carries placeholders.

    Called from literal parsing paths where desugaring into operators is impossible
    (initializers etc), so silent passthrough would hide user mistakes. With the
    feature flag disabled the placeholder-shaped content is rejected with the
    feature-not-enabled diagnostic instead.
    """
    assert token.type == TokenType.STRING
    assert isinstance(token.value, str)

    raw_body = str(token.text)[1:-1]
    for segment in _split_literal_body(raw_body):
        if isinstance(segment, _PlaceholderSegment):
            if (
                diagnostic := context.config.features.check_is_enabled(
                    Feature.STRING_INTERPOLATION,
                    at=_location_inside_token(token, segment.start),
                )
            ) is not None:
                # Same raise-instead-of-report reasoning as in the
                # statement-position gate above
                raise FatalError(diagnostic)

            raise FatalError(
                StringInterpolationInLiteralPositionError(
                    name=segment.name,
                    at=_location_inside_token(token, segment.start),
                ),
            )


def _ensure_interp_dependency(context: ParserContext, token: Token) -> None:
    """Lazily attach `runtime/interp.gof` as an implicit dependency once per module."""
    if INTERP_DEPENDENCY_NAME in context.module.dependencies:
        return

    request = ImportRequest(
        path=INTERP_MODULE_PATH,
        at=token.location,
        alias=INTERP_DEPENDENCY_NAME,
        names=(),
    )
    context.on_import_request(context, request)

    if INTERP_DEPENDENCY_NAME not in context.module.dependencies:
        # Loader reported its own diagnostics for unresolvable requests already
        raise FatalError(InterpolationHelperMissingError(at=token.location))


class _HelperKind(Enum):
    STR = auto()  # *string descriptor view
    CSTR = auto()  # NUL-terminated char buffer pointer
    BOOL = auto()  # word selection happens inside the helper
    INT = auto()  # decimal integer
    FLOAT = auto()  # fixed precision float


_HELPER_NAMES = {
    _HelperKind.STR: "__gofra_interp_append_str",
    _HelperKind.CSTR: "__gofra_interp_append_cstr",
    _HelperKind.BOOL: "__gofra_interp_append_bool",
    _HelperKind.INT: "__gofra_interp_append_i64",
    _HelperKind.FLOAT: "__gofra_interp_append_f64",
}


def _categorize(bound_type: Type) -> _HelperKind | None:
    """Classify interpolated variable bound_type into one of the runtime helper families."""
    if isinstance(bound_type, PointerType):
        inner = bound_type.points_to
        if isinstance(inner, StringType):
            return _HelperKind.STR
        if isinstance(inner, (ArrayType, SliceType)) and isinstance(
            inner.element_type,
            CharType,
        ):
            return _HelperKind.CSTR
        if isinstance(inner, CharType):
            return _HelperKind.CSTR
        return None

    if isinstance(bound_type, BoolType):
        return _HelperKind.BOOL
    if isinstance(bound_type, (IntegerType, CharType)):
        return _HelperKind.INT
    if isinstance(bound_type, (F32Type, F64Type)):
        return _HelperKind.FLOAT
    return None


def _best_match_for(context: ParserContext, word: str) -> str | None:
    matches = get_close_matches(
        word,
        context.scope.variables.keys() | context.scope.functions.keys(),
    )
    return matches[0] if matches else None


def _resolve_placeholder_variable(
    context: ParserContext,
    name: str,
    at: TokenLocation,
) -> Variable:
    holder = context.scope.lookup(name)
    if holder is None:
        raise FatalError(
            ParserUnknownIdentifierError(
                at=at,
                identifier=name,
                best_match=_best_match_for(context, name),
            ),
        )

    if not isinstance(holder, Variable):
        raise FatalError(
            InvalidInterpolationTargetError(
                name=name,
                kind=type(holder).__name__,
                at=at,
            ),
        )

    return holder


def _emit_helper_call(
    context: ParserContext,
    variable: Variable,
    kind: _HelperKind,
    token: Token,
) -> None:
    """Emit value-load operators followed by the helper call for one placeholder."""
    bound_type = variable.type

    match kind:
        case _HelperKind.INT:
            # TODO(@kirillzhosul): constant propagation
            context.push_new_operator(
                type=OperatorType.PUSH_VARIABLE_VALUE,
                token=token,
                operand=variable,
            )
            if not isinstance(bound_type, I64Type):
                # Narrow integers/chars are extended into the i64 helper slot
                context.push_new_operator(
                    type=OperatorType.STATIC_TYPE_CAST,
                    token=token,
                    operand=I64Type(),
                )
        case _HelperKind.CSTR:
            context.push_new_operator(
                type=OperatorType.PUSH_VARIABLE_VALUE,
                token=token,
                operand=variable,
            )
            if not (
                isinstance(bound_type, PointerType)
                and isinstance(bound_type.points_to, CharType)
            ):
                # Reinterpret other pointer flavors as a raw *char (REINTERPRET cast)
                context.push_new_operator(
                    type=OperatorType.STATIC_TYPE_CAST,
                    token=token,
                    operand=PointerType(CharType()),
                )
        case _HelperKind.BOOL:
            # The stored bit is all the helper needs to pick the word
            context.push_new_operator(
                type=OperatorType.PUSH_VARIABLE_VALUE,
                token=token,
                operand=variable,
            )
        case _HelperKind.FLOAT:
            context.push_new_operator(
                type=OperatorType.PUSH_VARIABLE_VALUE,
                token=token,
                operand=variable,
            )
            if not isinstance(bound_type, F64Type):
                context.push_new_operator(
                    type=OperatorType.STATIC_TYPE_CAST,
                    token=token,
                    operand=F64Type(),
                )
        case _HelperKind.STR:
            context.push_new_operator(
                type=OperatorType.PUSH_VARIABLE_VALUE,
                token=token,
                operand=variable,
            )

    context.push_new_operator(
        type=OperatorType.FUNCTION_CALL,
        token=token,
        operand=FunctionCallOperand(
            module=INTERP_DEPENDENCY_NAME,
            func=_HELPER_NAMES[kind],
        ),
    )


def try_emit_string_with_interpolation(
    context: ParserContext,
    token: Token,
) -> bool:
    """Desugar a STRING token carrying `{ident}` placeholders into helper calls.

    :returns: False when the string holds no placeholders (caller falls back to
        a plain PUSH_STRING), True when the full interpolation sequence was emitted.
    """
    assert token.type == TokenType.STRING
    assert isinstance(token.value, str)

    raw_body = str(token.text)[1:-1]
    segments = _split_literal_body(raw_body)
    if not any(isinstance(segment, _PlaceholderSegment) for segment in segments):
        return False

    if (
        diagnostic := context.config.features.check_is_enabled(
            Feature.STRING_INTERPOLATION,
            at=token.location,
        )
    ) is not None:
        # Flag off: surface the feature diagnostic. Raised (not reported)
        # because non-fatal diagnostics inside function bodies are collected
        # by a sub-context that never merges back into the module stream
        raise FatalError(diagnostic)

    _ensure_interp_dependency(context, token)

    # Shared scratch buffer lifecycle: reset before the first append, finish last
    # so the completed descriptor ends up alone on top of the operand stack
    context.push_new_operator(
        type=OperatorType.FUNCTION_CALL,
        token=token,
        operand=FunctionCallOperand(
            module=INTERP_DEPENDENCY_NAME,
            func="__gofra_interp_reset",
        ),
    )

    for segment in segments:
        match segment:
            case _LiteralChunk():
                chunk_value = unescape_text_literal(
                    segment.raw,
                    at=_location_inside_token(token, segment.start),
                )
                chunk_token = replace(token, value=chunk_value)
                context.push_new_operator(
                    type=OperatorType.PUSH_STRING,
                    token=chunk_token,
                    operand=chunk_value,
                )
                context.push_new_operator(
                    type=OperatorType.FUNCTION_CALL,
                    token=chunk_token,
                    operand=FunctionCallOperand(
                        module=INTERP_DEPENDENCY_NAME,
                        func=_HELPER_NAMES[_HelperKind.STR],
                    ),
                )
            case _PlaceholderSegment():
                at = _location_inside_token(token, segment.start)
                variable = _resolve_placeholder_variable(context, segment.name, at)

                kind = _categorize(variable.type)
                if kind is None:
                    raise FatalError(
                        UnsupportedInterpolatedTypeError(
                            type_name=str(variable.type),
                            at=at,
                        ),
                    )

                _emit_helper_call(context, variable, kind, token)

    context.push_new_operator(
        type=OperatorType.FUNCTION_CALL,
        token=token,
        operand=FunctionCallOperand(
            module=INTERP_DEPENDENCY_NAME,
            func="__gofra_interp_finish",
        ),
    )

    return True
