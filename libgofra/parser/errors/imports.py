from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from libgofra.diagnostics import DiagnosticSpec, Label, Severity
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ImportNotFound(DiagnosticSpec):
    code = "import-not-found"

    path: Path
    at: TokenLocation
    search_paths: Sequence[Path] = ()

    def message(self) -> str:
        return f"cannot find module '{self.path}'"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "module not found", primary=True),)

    def notes(self) -> Sequence[str]:
        if not self.search_paths:
            return ("no include search paths were configured",)
        searched = ", ".join(f"'{p}'" for p in self.search_paths)
        return (f"searched in: {searched}",)

    def help(self) -> str | None:
        return (
            "check the module path for typos or add its directory to the include paths"
        )


@dataclass(frozen=True, slots=True)
class DuplicateImport(DiagnosticSpec):
    code = "duplicate-import"
    severity = Severity.WARNING

    path: Path
    at: TokenLocation

    def message(self) -> str:
        return f"module '{self.path}' is already imported"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, "repeated import is ignored", primary=True),)

    def help(self) -> str | None:
        return "remove the redundant import"


@dataclass(frozen=True, slots=True)
class DuplicateImportName(DiagnosticSpec):
    code = "duplicate-import-name"

    name: str
    at: TokenLocation
    first_at: TokenLocation | None = None

    def message(self) -> str:
        return f"import name '{self.name}' is already in use"

    def labels(self) -> Sequence[Label]:
        labels = [Label(self.at, "name used again here", primary=True)]
        if self.first_at is not None:
            labels.append(Label(self.first_at, "first used here"))
        return tuple(labels)

    def help(self) -> str | None:
        return "give this import a different name"
