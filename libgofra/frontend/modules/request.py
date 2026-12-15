from dataclasses import dataclass
from pathlib import Path

from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class ImportedName:
    name: str
    alias: str | None = None


@dataclass(frozen=False, slots=False)
class ImportRequest:
    path: Path
    at: TokenLocation
    alias: str | None = None  # import "std" as s
    names: tuple[ImportedName, ...] = ()  # from "std" import a, b as c

    @property
    def is_named(self) -> bool:
        return bool(self.names)
