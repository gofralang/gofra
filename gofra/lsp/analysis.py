"""Bridge between the language server and the Gofra compiler.

The compiler is a batch oriented toolchain, so the analysis of a document is
performed by running the frontend, the type checker and the linter over the
document content, and by collecting everything they report.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from gofra.lsp.includes import include_paths
from gofra.lsp.positions import Position, Range, location_to_range
from gofra.lsp.protocol import (
    SEVERITY_ERROR,
    SEVERITY_HINT,
    SEVERITY_INFORMATION,
    SEVERITY_WARNING,
)
from libgofra.config.model import Config
from libgofra.diagnostics import InternalCompilerError
from libgofra.diagnostics.fatal import FatalError
from libgofra.diagnostics.model import Diagnostic as GofraDiagnostic
from libgofra.diagnostics.model import Severity
from libgofra.features.feature import Feature
from libgofra.features.flags import FeatureFlags
from libgofra.frontend.modules.loader import load_module_graph
from libgofra.lexer.tokens import TokenLocation
from libgofra.linter.config import LintConfig
from libgofra.linter.diagnostics import LintDiagnostic, LintLevel
from libgofra.linter.registry import get_default_registry
from libgofra.linter.runner import LintRunner
from libgofra.preprocessor.macros.registry import (
    MacrosRegistry,
    registry_from_raw_definitions,
)
from libgofra.resolve import resolve_module_operators
from libgofra.semantic.semantic import perform_semantic_validation
from libgofra.targets.infer_host import infer_host_target
from libgofra.typecheck import validate_type_safety

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from gofra.lsp.documents import Document
    from libgofra.hir.module import Module


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """A problem that was found in a document."""

    message: str
    range: Range
    severity: int
    code: str

    def to_lsp(self) -> dict[str, object]:
        """Convert the diagnostic into the protocol representation."""
        return {
            "range": self.range.to_lsp(),
            "severity": self.severity,
            "code": self.code,
            "source": "gofra",
            "message": self.message,
        }


@dataclass(frozen=True, slots=True)
class Analysis:
    """Result of the analysis of a single document."""

    module: Module | None
    diagnostics: tuple[Diagnostic, ...]


def analyze_document(
    document: Document,
    features: FeatureFlags | None = None,
) -> Analysis:
    """Analyze the given document and collect all found problems."""
    lines = document.text.splitlines(keepends=True)
    lsp_diagnostics: list[Diagnostic] = []

    target = infer_host_target()
    assert target

    config = Config(
        target=target,
        features=features
        if features is not None
        else FeatureFlags(
            frozenset(
                {
                    Feature.MODULES,
                    Feature.STRING_INTERPOLATION,
                    Feature.STRUCT_METHODS,
                },
            ),
        ),
    )
    try:
        module, diagnostics = load_module_graph(
            document.path,
            include_paths(document),
            macros=_macros(),
            source_lines=lines,
            config=config,
        )
        lsp_diagnostics.extend(_to_lsp(d, lines) for d in diagnostics)

        for dependent in module.visit_dependencies(include_self=True):
            lsp_diagnostics.extend(
                _to_lsp(d, lines) for d in resolve_module_operators(dependent, config)
            )

        lsp_diagnostics.extend(_safe(_semantic_diagnostics, module, lines, config))
        lsp_diagnostics.extend(_safe(_lint_diagnostics, module, lines, config))
        if not diagnostics.has_errors:
            lsp_diagnostics.extend(_safe(_typecheck_diagnostics, module, lines, config))
    except FatalError as fatal:
        return Analysis(
            module=None,
            diagnostics=(*lsp_diagnostics, _to_lsp(fatal.diagnostic, lines)),
        )

    return Analysis(module=module, diagnostics=tuple(lsp_diagnostics))


_SEVERITY = {
    Severity.ERROR: SEVERITY_ERROR,
    Severity.WARNING: SEVERITY_WARNING,
    Severity.INFO: SEVERITY_INFORMATION,
    Severity.HINT: SEVERITY_HINT,
}


def _safe(
    stage: Callable[[Module, Sequence[str], Config], list[Diagnostic]],
    module: Module,
    lines: Sequence[str],
    config: Config,
) -> list[Diagnostic]:
    """Run a stage so that a crash in it never kills the editor session."""
    try:
        return list(stage(module, lines, config))
    except FatalError as fatal:
        return [_to_lsp(fatal.diagnostic, lines)]
    except InternalCompilerError:
        raise
    except Exception:
        raise


def _to_lsp(d: GofraDiagnostic, lines: Sequence[str]) -> Diagnostic:
    """Convert a compiler diagnostic into an LSP diagnostic."""
    primary = next((label for label in d.labels if label.primary), None)
    if primary is None and d.labels:
        primary = d.labels[0]

    parts = [d.message, *d.notes]
    if d.help:
        parts.append(f"help: {d.help}")

    return Diagnostic(
        message="\n".join(parts),
        range=location_to_range(primary.span, lines) if primary else _zero_range(),
        severity=_SEVERITY[d.severity],
        code=d.code,
    )


def _zero_range() -> Range:
    return Range(start=_zero_position(), end=_zero_position())


def _lint_diagnostics(
    module: Module,
    lines: Sequence[str],
    _: Config,
) -> list[Diagnostic]:
    """Collect the diagnostics produced by the linter."""
    runner = LintRunner(
        registry=get_default_registry(),
        config=LintConfig(),
    )

    return [
        _lint_diagnostic_to_diagnostic(lint_diagnostic, lines)
        for lint_diagnostic in runner.check(module)
    ]


def _lint_diagnostic_to_diagnostic(
    lint_diagnostic: LintDiagnostic,
    lines: Sequence[str],
) -> Diagnostic:
    """Convert a linter diagnostic into a protocol diagnostic."""
    severity = SEVERITY_ERROR
    if lint_diagnostic.level == LintLevel.WARN:
        severity = SEVERITY_WARNING

    location = lint_diagnostic.at
    if location is None:
        location_range = Range(start=_zero_position(), end=_zero_position())
    else:
        location_range = location_to_range(location, lines)

    return Diagnostic(
        message=lint_diagnostic.message,
        range=location_range,
        severity=severity,
        code=lint_diagnostic.rule_id,
    )


def _typecheck_diagnostics(
    module: Module,
    lines: Sequence[str],  # noqa: ARG001
    _: Config,
) -> list[Diagnostic]:
    """Collect the diagnostics produced by the type checker."""
    validate_type_safety(
        module,
        on_lint_warning=None,
    )

    return []


def _semantic_diagnostics(
    module: Module,
    lines: Sequence[str],
    config: Config,
) -> list[Diagnostic]:
    """Collect the diagnostics produced by the semantic analysis."""
    return [
        _to_lsp(error, lines)
        for error in perform_semantic_validation(
            module,
            is_executable=False,
            entry_point_name=config.build.entry_point,
        )
    ]


def _macros() -> MacrosRegistry:
    """Build the macros registry that is used during the analysis."""
    target = infer_host_target()
    assert target
    return registry_from_raw_definitions(
        location=TokenLocation.cli(),
        definitions={},
    ).inject_propagated_defaults(target=target)


def _zero_position() -> Position:
    """Get the position of the very beginning of a document."""
    return Position(line=0, character=0)
