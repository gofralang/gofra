from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Generator, Sequence
    from pathlib import Path


class DiagnosticSink(Protocol):
    """Sink for compiler messages, timings, and subprocess commands."""

    def info(self, text: str) -> None: ...

    def warning(self, text: str) -> None: ...

    def command(self, argv: Sequence[str | Path]) -> None: ...

    @contextmanager
    def timer(self, label: str) -> Generator[None]: ...


class NullDiagnosticSink(DiagnosticSink):
    """Silent consumer, for tests and dry runs."""

    def info(self, text: str) -> None:
        _ = text

    def warning(self, text: str) -> None:
        _ = text

    def command(self, argv: Sequence[str | Path]) -> None:
        _ = argv

    @contextmanager
    def timer(self, label: str) -> Generator[None]:
        _ = label
        yield
