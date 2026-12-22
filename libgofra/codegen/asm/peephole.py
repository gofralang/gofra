"""Generic peephole pass harness over textual assembly lines."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from libgofra.codegen.asm.model import (
    AsmComment,
    AsmDirective,
    AsmLabel,
    AsmLine,
    AsmRawInstruction,
    AsmSection,
)


@dataclass(frozen=True, slots=True)
class PeepholeConfig:
    enabled: bool = False
    max_iterations: int = 4

    mov_self: bool = True
    add_sub_zero: bool = True
    branch_to_next_label: bool = True
    unreachable_after_terminator: bool = True
    redundant_push_pop: bool = True


@dataclass(frozen=True, slots=True)
class PeepholeMatch:
    replacement: tuple[AsmLine, ...] = ()
    consumed: int = 1


type PeepholeMatcher = Callable[[list[AsmLine], int], PeepholeMatch | None]
type PeepholePattern = tuple[str, PeepholeMatcher]


@dataclass
class PeepholeStats:
    iterations: int = 0
    applied: dict[str, int] = field(default_factory=dict)

    def record(self, pattern: str) -> None:
        self.applied[pattern] = self.applied.get(pattern, 0) + 1

    @property
    def total_applied(self) -> int:
        return sum(self.applied.values())


def is_peephole_transparent(line: AsmLine) -> bool:
    """Return whether a line carries no executable meaning for peephole windows."""
    if isinstance(line, AsmComment):
        return True
    return isinstance(line, AsmDirective) and line.name == "loc"


def next_significant(buffer: Sequence[AsmLine], index: int) -> int | None:
    for candidate in range(index + 1, len(buffer)):
        if is_peephole_transparent(buffer[candidate]):
            continue
        return candidate
    return None


def previous_significant(buffer: Sequence[AsmLine], index: int) -> int | None:
    for candidate in range(index - 1, -1, -1):
        if is_peephole_transparent(buffer[candidate]):
            continue
        return candidate
    return None


def is_peephole_barrier(line: AsmLine) -> bool:
    """Lines across which a pattern must never merge instructions."""
    if isinstance(line, (AsmLabel, AsmSection, AsmRawInstruction)):
        return True
    return isinstance(line, AsmDirective) and line.name != "loc"


def run_peephole(
    buffer: list[AsmLine],
    patterns: Sequence[PeepholePattern],
    *,
    max_iterations: int = 4,
) -> tuple[list[AsmLine], PeepholeStats]:
    stats = PeepholeStats()

    for iteration in range(max_iterations):
        stats.iterations = iteration + 1
        changed = False
        optimized: list[AsmLine] = []
        index = 0

        while index < len(buffer):
            for name, matcher in patterns:
                match = matcher(buffer, index)
                if match is None:
                    continue
                optimized.extend(match.replacement)
                index += match.consumed
                stats.record(name)
                changed = True
                break
            else:
                optimized.append(buffer[index])
                index += 1

        buffer = optimized
        if not changed:
            break

    return buffer, stats
