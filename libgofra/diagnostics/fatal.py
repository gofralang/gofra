from .model import Diagnostic
from .spec import DiagnosticSpec


class FatalError(Exception):
    """Execution cannot continue (missing input file, broken config)."""

    def __init__(self, spec: DiagnosticSpec | Diagnostic) -> None:
        self.diagnostic = (
            spec.to_diagnostic() if isinstance(spec, DiagnosticSpec) else spec
        )
        super().__init__(self.diagnostic.message)


class InternalCompilerError(Exception):
    """Compiler invariant violated: a Gofra bug. Never rendered as a user error."""
