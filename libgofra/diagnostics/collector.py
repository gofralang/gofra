from collections.abc import Iterable, Iterator

from .model import Diagnostic, Severity
from .spec import DiagnosticSpec


class Diagnostics:
    """Accumulates diagnostics so a stage can keep going (tolerant mode)."""

    def __init__(self, items: Iterable[Diagnostic] = ()) -> None:
        self._items: list[Diagnostic] = list(items)

    def report(self, item: DiagnosticSpec | Diagnostic) -> None:
        self._items.append(
            item.to_diagnostic() if isinstance(item, DiagnosticSpec) else item,
        )

    def extend(self, other: "Diagnostics | Iterable[Diagnostic]") -> None:
        self._items.extend(other)

    def __iter__(self) -> Iterator[Diagnostic]:
        return iter(self._items)

    def __len__(self) -> int:
        return len(self._items)

    @property
    def has_errors(self) -> bool:
        return any(d.severity is Severity.ERROR for d in self._items)

    @property
    def errors(self) -> tuple[Diagnostic, ...]:
        return tuple(d for d in self._items if d.severity is Severity.ERROR)
