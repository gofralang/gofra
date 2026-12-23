"""Build profiles: named bundles of configuration overrides."""

from enum import StrEnum

from libgofra.config.overrides import ConfigOverrides
from libgofra.optimizer.config import OptLevel


class Profile(StrEnum):
    """Named build profile."""

    DEV = "dev"
    DEBUG = "debug"
    RELEASE = "release"


DEBUG_INFO_ENABLED_CODEGEN: ConfigOverrides = {
    "emit_cfi": True,
    "dwarf_emit_dies": True,
    "dwarf_emit_locations": True,
}

DEBUG_INFO_DISABLED_CODEGEN: ConfigOverrides = {
    "emit_cfi": False,
    "dwarf_emit_dies": False,
    "dwarf_emit_locations": False,
}

DEBUG_INFO_ENABLED: ConfigOverrides = {
    "assembler": {"debug_symbols": True},
    "codegen": DEBUG_INFO_ENABLED_CODEGEN,
    "linker": {"strip_debug_info": False},
}

DEBUG_INFO_DISABLED: ConfigOverrides = {
    "assembler": {"debug_symbols": False},
    "codegen": DEBUG_INFO_DISABLED_CODEGEN,
    "linker": {"strip_debug_info": True},
}

PROFILE_OVERRIDES: dict[Profile, ConfigOverrides] = {
    Profile.DEV: {
        "optimizer": {"level": OptLevel.NONE},
        "codegen": {"emit_cfi": False},
    },
    Profile.DEBUG: {
        "optimizer": {"level": OptLevel.NONE},
        **DEBUG_INFO_ENABLED,
    },
    Profile.RELEASE: {
        "optimizer": {"level": OptLevel.GENERAL},
        "assembler": {"debug_symbols": False},
        "codegen": {
            **DEBUG_INFO_DISABLED_CODEGEN,
            # Compiler comments are only useful for debugging the codegen.
            "no_compiler_comments": True,
        },
        # Release also drops symbols that are not reachable from the entry point.
        "linker": {"strip_debug_info": True, "strip_dead_symbols": True},
    },
}
