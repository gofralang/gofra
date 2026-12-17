import contextlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from libgofra.diagnostics import DiagnosticSpec, Label
from libgofra.lexer.tokens import Token


@dataclass(frozen=True, slots=True)
class IncludeFileNotFound(DiagnosticSpec):
    code = "preprocessor-include-file-not-found"

    include_token: Token
    include_path: Path
    search_paths: Sequence[Path] = ()

    def message(self) -> str:
        return f"cannot include file '{self.include_path}'"

    def labels(self) -> Sequence[Label]:
        return (
            Label(self.include_token.location, "file does not exist", primary=True),
        )

    def notes(self) -> Sequence[str]:
        notes = []
        with contextlib.suppress(OSError, RuntimeError):
            notes.append(
                f"requested path directly resolves to '{self.include_path.resolve()}'",
            )
        if self.search_paths:
            searched = ", ".join(f"'{p}'" for p in self.search_paths)
            notes.append(f"searched in include directories: {searched}")
        return tuple(notes)

    def help(self) -> str | None:
        return "check the file name and path, or update the include directory paths"


@dataclass(frozen=True, slots=True)
class IncludeNoPath(DiagnosticSpec):
    code = "preprocessor-include-no-path"

    include_token: Token

    def message(self) -> str:
        return "'include' has no path"

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.include_token.location,
                "expected a path after this",
                primary=True,
            ),
        )

    def help(self) -> str | None:
        return 'add the path as a string, e.g. `include "file.gof"`'


@dataclass(frozen=True, slots=True)
class IncludeNonStringName(DiagnosticSpec):
    code = "preprocessor-include-non-string-name"

    include_path_token: Token

    def message(self) -> str:
        return "include path must be a string"

    def labels(self) -> Sequence[Label]:
        kind = self.include_path_token.type.name.lower()
        return (
            Label(
                self.include_path_token.location,
                f"expected a string, got {kind}",
                primary=True,
            ),
        )

    def help(self) -> str | None:
        return "wrap the path in double quotes"


@dataclass(frozen=True, slots=True)
class IncludeCurrentFile(DiagnosticSpec):
    code = "preprocessor-include-current-file"

    include_path_token: Token

    def message(self) -> str:
        return "file includes itself"

    def labels(self) -> Sequence[Label]:
        return (
            Label(
                self.include_path_token.location,
                "this is the current file",
                primary=True,
            ),
        )

    def notes(self) -> Sequence[str]:
        return ("including the current file has no effect",)

    def help(self) -> str | None:
        return "remove the self-include or fix the path"
