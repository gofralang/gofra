from collections.abc import Sequence
from dataclasses import dataclass
from difflib import get_close_matches

from libgofra.diagnostics import DiagnosticSpec, Severity
from libgofra.features.feature import Feature


@dataclass(frozen=True, slots=True)
class UnknownFeatureError(DiagnosticSpec):
    """Unknown feature name from CLI or config. Has no source location."""

    code = "unknown-feature"
    severity = Severity.ERROR

    names: Sequence[str]

    def message(self) -> str:
        return f"unknown feature{'s' if len(self.names) > 1 else ''} " + ", ".join(
            f"'{n}'" for n in self.names
        )

    def notes(self) -> Sequence[str]:
        known = [f.cli_name for f in Feature]
        out = []
        for n in self.names:
            match = get_close_matches(n.replace("_", "-"), known, n=1)
            if match:
                out.append(f"'{n}': did you mean '{match[0]}'?")
        return tuple(out)

    def help(self) -> str | None:
        return f"known features: {', '.join(f.cli_name for f in Feature)}"
