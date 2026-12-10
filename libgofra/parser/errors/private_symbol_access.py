from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class PrivateSymbolAccessError(DiagnosticSpec):
    """An internal (private) function is accessed from an external module."""

    code = "private-symbol-access"

    symbol_name: str
    symbol: Literal["function", "variable"]
    defined_at: TokenLocation
    call_site: TokenLocation
    target_module: str

    def message(self) -> str:
        return f"{self.symbol} '{self.symbol_name}' is private to module '{self.target_module}'"

    def labels(self) -> Sequence[Label]:
        return (
            Label(self.call_site, f"private {self.symbol} used here", primary=True),
            Label(self.defined_at, "defined as private here"),
        )

    def notes(self) -> Sequence[str]:
        return ("private symbols are not exported from their home module",)

    def help(self) -> str | None:
        return (
            f"mark '{self.symbol_name}' as public in module "
            f"'{self.target_module}', or avoid using it from other modules"
        )
