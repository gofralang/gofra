from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LinkerResult:
    in_files: Iterable[Path]
    out_file: Path  # noqa: vulture

    raw_command: Sequence[str | Path]

    raw_stderr: str | bytes | None
    raw_stdout: str | bytes | None

    returncode: int
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.returncode == 0

    @property
    def stdout(self) -> str:
        if self.raw_stdout is None:
            return ""
        if isinstance(self.raw_stdout, bytes):
            return self.raw_stdout.decode(errors="replace")
        return self.raw_stdout

    @property
    def command(self) -> str:
        return " ".join(map(str, self.raw_command))

    @property
    def stderr(self) -> str:
        if self.raw_stderr is None:
            return ""
        if isinstance(self.raw_stderr, bytes):
            return self.raw_stderr.decode(errors="replace")
        return self.raw_stderr
