from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec
from libgofra.linker.result import LinkerResult

MAX_OUTPUT_LINES = 20


@dataclass(frozen=True, slots=True)
class LinkerFailure(DiagnosticSpec):
    code = "linker-failure"

    failure: LinkerResult
    total: int | None = None

    def message(self) -> str:
        files = ", ".join(f"'{f}'" for f in self.failure.in_files)
        return f"linker failed on linking {files}"

    def notes(self) -> Sequence[str]:
        r = self.failure
        status = "timed out" if r.timed_out else f"exit code {r.returncode}"

        notes = [status, f"command: {r.command}"]

        output = (r.stderr.strip() or r.stdout.strip()).splitlines()
        if not output:
            notes.append("  (linker produced no output)")
            return notes

        shown = output[:MAX_OUTPUT_LINES]
        notes.extend(f"  {line}" for line in shown)
        if len(output) > len(shown):
            notes.append(f"  ... ({len(output) - len(shown)} more lines)")
        return notes

    def help(self) -> str | None:
        return "check the linker output in notes; object files or linker flags may be invalid for this target"
