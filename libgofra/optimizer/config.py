from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import assert_never


class OptLevel(StrEnum):
    """Named optimization preset."""

    NONE = "none"
    GENERAL = "general"
    ALL = "all"


@dataclass
class OptimizerConfig:
    """Configuration for optimizer passes."""

    level: OptLevel = OptLevel.NONE

    # Feature flags
    do_function_inlining: bool = False
    do_dead_code_elimination: bool = False

    # Specific options
    dead_code_aggressive_from_entry_point: bool = False

    # Fine tuning optimizations
    function_inlining_max_operators: int = 10
    function_inlining_max_iterations: int = 128
    dead_code_elimination_max_iterations: int = 128


def build_default_optimizer_config_from_level(
    level: OptLevel,
) -> OptimizerConfig:
    """Construct optimizer config with default settings inferred from level."""
    match level:
        case OptLevel.NONE:
            return OptimizerConfig(level=level)
        case OptLevel.GENERAL:
            return OptimizerConfig(
                level=level,
                do_dead_code_elimination=True,
                do_function_inlining=False,
            )
        case OptLevel.ALL:
            return OptimizerConfig(
                level=level,
                do_dead_code_elimination=True,
                do_function_inlining=True,
            )
        case _:
            assert_never(level)
