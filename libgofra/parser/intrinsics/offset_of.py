from gofra.lsp.analysis import Severity
from libgofra.diagnostics import Label
from libgofra.diagnostics.fatal import FatalError
from libgofra.diagnostics.model import Diagnostic
from libgofra.hir.operator import OperatorType
from libgofra.lexer import Token, TokenType
from libgofra.parser._context import ParserContext
from libgofra.parser.type_parser import parse_concrete_type_from_tokenizer
from libgofra.types.composite import StructureType


def parse_offset_of_intrinsic(context: ParserContext, token: Token) -> None:
    struct_type = parse_concrete_type_from_tokenizer(
        context,
        allow_inferring_variable_types=True,
    )
    if not isinstance(struct_type, StructureType):
        raise FatalError(
            Diagnostic(
                code="offset-of-expected-structure-type",
                severity=Severity.ERROR,
                message="Expected structure type for offset of",
                notes=(
                    f"Got {struct_type}, which is not a structure type",
                    "'offset of' expects structure type",
                ),
                labels=(
                    Label(
                        span=token.location,
                        message="offset-of here",
                        primary=True,
                    ),
                ),
            ),
        )

    context.expect_token(TokenType.IDENTIFIER)
    field_token = context.next_token()

    field_name = field_token.text
    if not struct_type.has_field(field_name):
        context.report(
            Diagnostic(
                code="unknown-struct-field",
                severity=Severity.ERROR,
                message=f"Field {field_name} does not belongs to {struct_type}",
                notes=(
                    f"Known fields: {', '.join(struct_type.natural_fields.keys())}",
                ),
                labels=(
                    Label(
                        span=field_token.location,
                        message="field name here",
                        primary=True,
                    ),
                ),
            ),
        )
        return context.push_new_operator(
            OperatorType.PUSH_INTEGER,
            token=token,
            operand=0,
        )

    return context.push_new_operator(
        OperatorType.PUSH_INTEGER,
        token=token,
        operand=struct_type.get_field_offset(field_name),
    )
