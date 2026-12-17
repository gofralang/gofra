from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import ClassVar

from .model import Diagnostic, Label, Severity


class DiagnosticSpec(ABC):
    """Description of one kind of problem. Data, not an exception: never raised.

    Report it with `sink.report(spec)`. For a fatal case wrap it in `FatalError`.
    """

    code: ClassVar[str]  # kebab-case, unique, stable
    severity: ClassVar[Severity] = Severity.ERROR

    @abstractmethod
    def message(self) -> str: ...

    def labels(self) -> Sequence[Label]:
        return ()

    def notes(self) -> Sequence[str]:
        return ()

    def help(self) -> str | None:
        return None

    def to_diagnostic(self) -> Diagnostic:
        return Diagnostic(
            code=self.code,
            severity=self.severity,
            message=self.message(),
            labels=tuple(self.labels()),
            notes=tuple(self.notes()),
            help=self.help(),
        )
