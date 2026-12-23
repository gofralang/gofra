import pytest

from libgofra.config.model import Config
from libgofra.config.overrides import apply_overrides
from libgofra.config.profiles import Profile
from libgofra.config.resolve import resolve_config
from libgofra.optimizer.config import OptLevel
from libgofra.targets import Target


def _config() -> Config:
    return Config(target=Target.from_triplet("arm64-apple-darwin"))


def test_dev_profile_keeps_dwarf_disabled() -> None:
    config = resolve_config(_config(), profile=Profile.DEV)

    assert config.optimizer.level is OptLevel.NONE
    assert not config.optimizer.do_function_inlining
    assert not config.codegen.dwarf_emit_dies
    assert not config.codegen.dwarf_emit_locations
    assert not config.codegen.peephole.enabled
    assert not config.codegen.omit_unused_frame_pointers


def test_debug_profile_enables_debug_information() -> None:
    config = resolve_config(_config(), profile=Profile.DEBUG)

    assert config.optimizer.level is OptLevel.NONE
    assert config.codegen.dwarf_emit_dies
    assert config.codegen.dwarf_emit_locations
    assert config.codegen.emit_cfi
    assert config.assembler.debug_symbols
    assert not config.linker.strip_debug_info


def test_release_profile_enables_general_optimizations() -> None:
    config = resolve_config(_config(), profile=Profile.RELEASE)

    assert config.optimizer.level is OptLevel.GENERAL
    assert not config.optimizer.do_function_inlining
    assert config.optimizer.do_dead_code_elimination
    assert config.codegen.peephole.enabled
    assert config.codegen.omit_unused_frame_pointers
    assert config.linker.strip_debug_info
    assert config.linker.strip_dead_symbols
    assert config.codegen.no_compiler_comments
    assert not config.codegen.dwarf_emit_dies


def test_dev_and_debug_profiles_keep_compiler_comments() -> None:
    for profile in (Profile.DEV, Profile.DEBUG):
        config = resolve_config(_config(), profile=profile)
        assert not config.codegen.no_compiler_comments


def test_explicit_level_overrides_profile() -> None:
    config = resolve_config(_config(), profile=Profile.RELEASE, level=OptLevel.NONE)

    assert config.optimizer.level is OptLevel.NONE
    assert not config.optimizer.do_function_inlining
    assert not config.codegen.peephole.enabled


def test_explicit_overrides_win_over_level() -> None:
    config = resolve_config(
        _config(),
        profile=Profile.RELEASE,
        overrides=({"optimizer": {"do_dead_code_elimination": False}},),
    )

    assert not config.optimizer.do_dead_code_elimination


def test_all_level_enables_every_implemented_pass() -> None:
    config = resolve_config(_config(), level=OptLevel.ALL)

    assert config.optimizer.do_function_inlining
    assert config.optimizer.do_dead_code_elimination


def test_unknown_override_field_is_rejected() -> None:
    with pytest.raises(AttributeError):
        apply_overrides(_config(), {"no_such_field": True})
