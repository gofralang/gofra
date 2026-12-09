"""Diagnostics for the whole compiler.

* `Diagnostic` is plain immutable data; CLI and LSP render only this.
* A `DiagnosticSpec` subclass describes one kind of problem (code, message,
  labels, notes, help). It is NOT an exception.
* Stages report into a `DiagnosticSink` and keep going (tolerant mode);
  the driver decides whether to stop.
* `FatalError` is the only user-facing exception: for cases where nothing can
  continue. `InternalCompilerError` is a compiler bug.
"""

from .collector import Diagnostics
from .fatal import FatalError, InternalCompilerError
from .model import Diagnostic, Label, Severity
from .spec import DiagnosticSpec

__all__ = [
    "Diagnostic",
    "DiagnosticSpec",
    "Diagnostics",
    "FatalError",
    "InternalCompilerError",
    "Label",
    "Severity",
]
