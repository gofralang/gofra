"""AArch64 peephole pass over the buffered assembly."""

from libgofra.codegen.asm import BufferedAssemblyWriter
from libgofra.codegen.asm.peephole import (
    PeepholeConfig,
    PeepholePattern,
    PeepholeStats,
    run_peephole,
)
from libgofra.codegen.backends.aarch64.peephole.patterns import (
    match_add_sub_zero,
    match_branch_to_next_label,
    match_mov_self,
    match_redundant_push_pop,
    match_unreachable_after_terminator,
)

# Local debug switch: print applied peephole statistics.
SHOW_PEEPHOLE_STATS = False

_ALL_PATTERNS: tuple[PeepholePattern, ...] = (
    ("mov_self", match_mov_self),
    ("add_sub_zero", match_add_sub_zero),
    ("branch_to_next_label", match_branch_to_next_label),
    ("unreachable_after_terminator", match_unreachable_after_terminator),
    ("redundant_push_pop", match_redundant_push_pop),
)


def build_enabled_patterns(config: PeepholeConfig) -> list[PeepholePattern]:
    return [
        (name, matcher)
        for name, matcher in _ALL_PATTERNS
        if getattr(config, name, False)
    ]


def peephole_isa_optimizer_pass(
    writer: BufferedAssemblyWriter,
    config: PeepholeConfig | None = None,
) -> PeepholeStats:
    config = config or PeepholeConfig()
    if not config.enabled:
        return PeepholeStats()

    patterns = build_enabled_patterns(config)
    writer.buffer, stats = run_peephole(
        writer.buffer,
        patterns,
        max_iterations=config.max_iterations,
    )

    if SHOW_PEEPHOLE_STATS:
        applied = (
            ", ".join(
                f"{name}={count}"
                for name, count in sorted(stats.applied.items(), reverse=False)
            )
            or "nothing"
        )
        print(
            f"[peephole] iterations={stats.iterations} "
            f"total={stats.total_applied} ({applied})",
        )

    return stats
