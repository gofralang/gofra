"""Lint rule that finds TODO-like markers in source code comments."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from libgofra.lexer.io import open_source_file_line_stream
from libgofra.lexer.lexer import tokenize_from_raw
from libgofra.lexer.tokens import TokenType
from libgofra.linter.diagnostics import LintDiagnostic, LintLevel

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

    from libgofra.hir.module import Module
    from libgofra.lexer.tokens import Token
    from libgofra.linter.context import LintContext


@dataclass(frozen=True, slots=True)
class TodoCommentRule:
    id = "todo-comment"
    description = (
        "Comment contains a TODO-like marker (TODO/FIXME/HACK by default). "
        "Resolve the task or remove the marker."
    )
    # Disabled by default: enable it with `--warn todo-comment`
    # (or promote to a build error with `--deny todo-comment`)
    level = LintLevel.ALLOW

    def check(self, module: Module, context: LintContext) -> Iterable[LintDiagnostic]:
        markers = context.config.todo_markers
        if not markers:
            return

        source_paths: list[Path] = [module.path]
        if context.config.todo_scan_includes:
            source_paths.extend(module.included_paths)

        patterns = tuple(re.compile(rf"\b{re.escape(marker)}\b") for marker in markers)
        for source_path in source_paths:
            for comment in _scan_comments(source_path):
                for pattern, marker in zip(patterns, markers, strict=True):
                    if pattern.search(comment.text):
                        yield LintDiagnostic(
                            rule_id=self.id,
                            level=self.level,
                            message=(
                                f"'{marker}' marker found in comment "
                                f"at {comment.location}: {comment.text.strip()}"
                            ),
                            at=comment.location,
                        )
                        # One diagnostic per comment, even if it holds several markers
                        break


def _scan_comments(path: Path) -> Iterator[Token]:
    """Yield comment tokens of a source file (comment-aware lexing).

    Uses the lexer itself, so markers inside string literals are never
    treated as comments.
    """
    lines = open_source_file_line_stream(path)
    for token in tokenize_from_raw(path, lines, emit_comments=True):
        if token.type == TokenType.COMMENT:
            yield token
