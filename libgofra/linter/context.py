from dataclasses import dataclass, field

from libgofra.hir.analysis.call_graph import CallGraph
from libgofra.hir.module import Module
from libgofra.linter.references import References


@dataclass
class LintContext:
    module: Module
    call_graph: CallGraph | None = None
    references: References = field(default_factory=References)
