from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from libgofra.diagnostics import DiagnosticSpec

if TYPE_CHECKING:
    from libgofra.assembler.result import AssemblyResult

MAX_STDERR_LINES = 20


@dataclass(frozen=True, slots=True)
class AssemblerFailure(DiagnosticSpec):
    code = "assembler-failure"

    failures: "Sequence[AssemblyResult]"
    total: int | None = None

    def message(self) -> str:
        n = len(self.failures)
        if n == 1:
            return f"assembler failed on '{self.failures[0].in_file}'"
        of = f" of {self.total}" if self.total else ""
        return f"assembler failed on {n}{of} files"

    def notes(self) -> Sequence[str]:
        notes: list[str] = []
        for r in self.failures:
            status = "timed out" if r.timed_out else f"exit code {r.returncode}"
            notes.append(f"{r.in_file}: {status}")
            notes.append(f"  command: {r.command}")
            stderr = r.stderr.strip().splitlines()
            shown = stderr[:MAX_STDERR_LINES]
            notes.extend(f"  {line}" for line in shown)
            if len(stderr) > len(shown):
                notes.append(f"  ... ({len(stderr) - len(shown)} more lines)")
        return notes

    def help(self) -> str | None:
        return "check the assembler output above; generated assembly may be invalid for this target"
