from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label


@dataclass(frozen=True, slots=True)
class NoMainEntryFunctionError(DiagnosticSpec):
    code = "no-main-entry-function"

    expected_entry_name: str

    def message(self) -> str:
        return f"no entry point function '{self.expected_entry_name}' found"

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return (
            (
                f"expected an executable entry point symbol named "
                f"'{self.expected_entry_name}', but it is missing"
            ),
            (
                "define your entry function, or compile with an output format "
                "that does not require an entry point"
            ),
        )

    def help(self) -> str | None:
        return (
            "define the entry function, or use `--entry-point [name]` "
            "to redefine the entry point symbol name"
        )
