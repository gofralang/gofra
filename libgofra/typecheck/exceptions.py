from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.hir.function import Function
from libgofra.hir.operator import Operator
from libgofra.lexer.tokens import TokenLocation
from libgofra.types._base import Type


@dataclass(frozen=True, slots=True)
class TypecheckInvalidOperatorArgumentTypeError(DiagnosticSpec):
    code = "typecheck-invalid-operator-argument-type"

    expected_type: Sequence[type[Type]]
    actual_type: Type
    operator: Operator
    contract: Sequence[Sequence[type[Type]]]
    type_stack: Sequence[Type]

    @property
    def at(self) -> TokenLocation:
        return self.operator.location

    def message(self) -> str:
        expected = " | ".join(t.__name__ for t in self.expected_type)
        return (
            f"type safety check failed: expected [{expected}], got '{self.actual_type}'"
        )

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.at,
                f"argument of type '{self.actual_type}'",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        contract = ", ".join(
            [" | ".join(t.__name__ for t in union) for union in self.contract],
        )
        type_stack = ", ".join(map(repr, self.type_stack))
        return (
            f"'{self.operator.token.text}' contract is: [{contract}]",
            f"actual type stack is: {type_stack}",
        )

    def help(self) -> str | None:
        return "check the argument types, or add an explicit typecast"


@dataclass(frozen=True, slots=True)
class TypecheckInvalidBinaryMathArithmeticsError(DiagnosticSpec):
    code = "typecheck-invalid-binary-math-arithmetics"

    actual_lhs_type: Type
    actual_rhs_type: Type
    operator: Operator

    @property
    def at(self) -> TokenLocation:
        return self.operator.location

    def message(self) -> str:
        return (
            f"binary math operator '{self.operator.token.text}' expects "
            f"both operands to be INT"
        )

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.at,
                f"operands '{self.actual_lhs_type}' and '{self.actual_rhs_type}'",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        return (
            (
                f"got '{self.actual_lhs_type}' on the left and "
                f"'{self.actual_rhs_type}' on the right"
            ),
            "expected contract: [INT, INT]",
            f"actual contract: [{self.actual_lhs_type}, {self.actual_rhs_type}]",
            "pointer arithmetics is disallowed within binary math operators",
        )

    def help(self) -> str | None:
        return "use integer operands, or use the pointer-arithmetics safe operators"


@dataclass(frozen=True, slots=True)
class TypecheckInvalidPointerArithmeticsError(DiagnosticSpec):
    code = "typecheck-invalid-pointer-arithmetics"

    actual_lhs_type: Type
    actual_rhs_type: Type
    operator: Operator

    @property
    def at(self) -> TokenLocation:
        return self.operator.location

    def message(self) -> str:
        return f"invalid pointer arithmetics for operator '{self.operator.token.text}'"

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.at,
                f"operands '{self.actual_lhs_type}' and '{self.actual_rhs_type}'",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        return (
            "expected contract: [PTR*, INT]",
            f"actual contract: [{self.actual_lhs_type}, {self.actual_rhs_type}]",
        )

    def help(self) -> str | None:
        return "use a pointer on the left and an integer on the right"


@dataclass(frozen=True, slots=True)
class TypecheckFunctionTypeContractOutViolatedError(DiagnosticSpec):
    code = "typecheck-function-type-contract-out-violated"

    function: Function
    type_stack: Sequence[Type]

    def message(self) -> str:
        return (
            f"function '{self.function.name}' violates its type contract out "
            f"'{self.function.return_type}'"
        )

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.function.defined_at,
                "function defined here",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        return (f"actual stack at the end is: {self.type_stack}",)

    def help(self) -> str | None:
        return "ensure the function leaves the expected value on the stack"


@dataclass(frozen=True, slots=True)
class TypecheckNotEnoughOperatorArgumentsError(DiagnosticSpec):
    code = "typecheck-not-enough-operator-arguments"

    types_on_stack: Sequence[Type]
    required_args: int
    operator: Operator

    @property
    def at(self) -> TokenLocation:
        return self.operator.location

    def message(self) -> str:
        return (
            f"type safety check failed: expected {self.required_args} "
            f"argument(s), got {len(self.types_on_stack)}"
        )

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "operator used here", primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            (
                f"operator '{self.operator.token.text}' requires "
                f"{self.required_args} argument(s) on the stack"
            ),
            "did you miss some arguments?",
        )

    def help(self) -> str | None:
        return "push the missing arguments onto the stack"


@dataclass(frozen=True, slots=True)
class TypecheckBlockStackMismatchError(DiagnosticSpec):
    code = "typecheck-block-stack-mismatch"

    operator_begin: Operator
    operator_end: Operator
    stack_before_block: Sequence[Type]
    stack_after_block: Sequence[Type]

    def message(self) -> str:
        return (
            f"stack mismatch: '{self.operator_begin.token.text}' block "
            f"modifies the stack state"
        )

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.operator_begin.location,
                "block begins here",
                primary=True,
            ),
            Label(self.operator_end.location, "block ends here"),
        )

    def notes(self) -> Sequence[str]:
        return (
            f"before block stack types were: {self.stack_before_block}",
            f"after block stack types became: {self.stack_after_block}",
            "blocks should not modify stack state; ensure the stacks are the same",
        )

    def help(self) -> str | None:
        return "restore the stack state at the end of the block"
