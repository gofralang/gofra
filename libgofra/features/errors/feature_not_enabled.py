from collections.abc import Sequence
from dataclasses import dataclass

from libgofra.diagnostics import DiagnosticSpec, Label, Severity
from libgofra.features.feature import Feature
from libgofra.lexer.tokens import TokenLocation


@dataclass(frozen=True, slots=True)
class FeatureNotEnabledError(DiagnosticSpec):
    """Source uses syntax of a feature that is turned off."""

    code = "feature-not-enabled"
    severity = Severity.ERROR

    feature: Feature
    at: TokenLocation

    def message(self) -> str:
        return f"feature '{self.feature.cli_name}' is not enabled"

    def labels(self) -> Sequence[Label]:
        return (Label(self.at, self.feature.description, primary=True),)

    def notes(self) -> Sequence[str]:
        return (
            f"this feature is {self.feature.stage.value} and may change or break code",
        )

    def help(self) -> str | None:
        return f"enable it with `--feature {self.feature.cli_name}` CLI flag"
