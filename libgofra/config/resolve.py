"""Resolution of the effective compiler configuration from layered overrides."""

from collections.abc import Iterable

from libgofra.config.model import Config
from libgofra.config.overrides import ConfigOverrides, apply_overrides
from libgofra.config.profiles import PROFILE_OVERRIDES, Profile
from libgofra.optimizer.config import (
    OptLevel,
    build_default_optimizer_config_from_level,
)

LEVEL_CODEGEN_OVERRIDES: dict[OptLevel, ConfigOverrides] = {
    OptLevel.NONE: {
        "peephole": {"enabled": False},
        "omit_unused_frame_pointers": False,
    },
    OptLevel.GENERAL: {
        "peephole": {"enabled": True},
        "omit_unused_frame_pointers": True,
    },
    OptLevel.ALL: {
        "peephole": {"enabled": True},
        "omit_unused_frame_pointers": True,
    },
}


def resolve_config(
    config: Config,
    *,
    profile: Profile = Profile.DEV,
    level: OptLevel | None = None,
    overrides: Iterable[ConfigOverrides] = (),
) -> Config:
    """Apply profile, optimization level and explicit overrides in priority order.

    Priority (low to high): defaults -> profile -> level -> explicit overrides.
    """
    apply_overrides(config, PROFILE_OVERRIDES[profile])

    if level is not None:
        config.optimizer.level = level

    config.optimizer = build_default_optimizer_config_from_level(
        config.optimizer.level,
    )
    apply_overrides(config.codegen, LEVEL_CODEGEN_OVERRIDES[config.optimizer.level])

    for layer in overrides:
        apply_overrides(config, layer)

    return config
