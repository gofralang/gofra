from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from libgofra.diagnostics.spec import DiagnosticSpec


def _resolve_note(path: Path) -> Sequence[str]:
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError):
        return ()
    return () if resolved == path else (f"resolves to: '{resolved}'",)


@dataclass(frozen=True, slots=True)
class IOFileDoesNotExistsError(DiagnosticSpec):
    code = "io-file-does-not-exist"

    path: Path

    def message(self) -> str:
        return f"file not found: '{self.path}'"

    def notes(self) -> Sequence[str]:
        return _resolve_note(self.path)

    def help(self) -> str | None:
        return "ensure the file (or symlink target) exists and the path is correct"


@dataclass(frozen=True, slots=True)
class IOFileNotAnFileError(DiagnosticSpec):
    code = "io-file-not-a-file"

    path: Path
    _is_dir: bool = field(init=False, default=False)

    def __post_init__(self) -> None:
        try:
            is_dir = self.path.is_dir()
        except OSError:
            is_dir = False
        object.__setattr__(self, "_is_dir", is_dir)  # снимок на момент создания

    def message(self) -> str:
        kind = "a directory" if self._is_dir else "not a regular file"
        return f"'{self.path}' is {kind}"

    def notes(self) -> Sequence[str]:
        return _resolve_note(self.path)

    def help(self) -> str | None:
        if self._is_dir:
            return (
                "pass a path to a file inside the directory, not the directory itself"
            )
        return "ensure the path points to a regular file (not a socket, device, etc.)"


@dataclass(frozen=True, slots=True)
class IOFileNotAnTextFileError(DiagnosticSpec):
    code = "io-file-not-a-text-file"

    path: Path

    def message(self) -> str:
        return f"file '{self.path}' is not a valid UTF-8 text file"

    def notes(self) -> Sequence[str]:
        return _resolve_note(self.path)

    def help(self) -> str | None:
        return "re-save the file as UTF-8 or make sure it is not a binary file"
