from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from libgofra.linter.diagnostics import LintLevel

if TYPE_CHECKING:
    from libgofra.linter.rule import LintRule


@dataclass
class LintConfig:
    overrides: dict[str, LintLevel] = field(default_factory=dict)

    display_warnings: bool = False

    # Comment markers scanned by the `todo-comment` rule
    # (matched case-sensitively as whole words)
    todo_markers: tuple[str, ...] = field(default=("TODO", "FIXME", "HACK"))

    # Scan transitive `#include` sources of a module in addition to the
    # module's own file (`todo-comment` rule)
    todo_scan_includes: bool = True

    def level_for(self, rule: LintRule) -> LintLevel:
        return self.overrides.get(rule.id, rule.level)

    def is_enabled(self, rule: LintRule) -> bool:
        return self.level_for(rule) != LintLevel.ALLOW
