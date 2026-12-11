from pathlib import Path

import pytest

from libgofra.diagnostics import FatalError
from libgofra.features.feature import Feature
from libgofra.features.flags import FeatureFlags
from libgofra.lexer.tokens import TokenLocation


def _loc() -> TokenLocation:
    return TokenLocation(filepath=Path("t.gof"), line_number=0, col_number=0)


def test_defaults_follow_enum() -> None:
    flags = FeatureFlags()
    for f in Feature:
        assert (f in flags) == f.default


def test_from_names_accepts_both_spellings() -> None:
    flags = FeatureFlags.from_names(["best-fitting-number-inference", "slices"])
    assert Feature.BEST_FITTING_NUMBER_INFERENCE in flags
    assert Feature.SLICES in flags


def test_from_names_underscore_spelling() -> None:
    assert Feature.BEST_FITTING_NUMBER_INFERENCE in FeatureFlags.from_names(
        ["best_fitting_number_inference"],
    )


def test_unknown_feature_is_fatal_with_all_names() -> None:
    with pytest.raises(FatalError) as exc:
        FeatureFlags.from_names(["mod", "asd"])
    d = exc.value.diagnostic
    assert d.code == "unknown-feature"
    assert "'mod'" in d.message
    assert "'asd'" in d.message
    assert any("modules" in n for n in d.notes)


def test_without_names_keeps_previous_state() -> None:
    flags = FeatureFlags.from_names(["slices"]).without_names(["modules"])
    assert Feature.SLICES in flags
    assert Feature.MODULES not in flags


def test_without_names_unknown_is_fatal() -> None:
    with pytest.raises(FatalError):
        FeatureFlags().without_names(["nope"])


def test_with_enabled_and_disabled_are_immutable() -> None:
    base = FeatureFlags()
    changed = base.with_enabled(Feature.SLICES)
    assert Feature.SLICES not in base
    assert Feature.SLICES in changed
    assert Feature.SLICES not in changed.with_disabled(Feature.SLICES)


def test_validate_enabled_passes_when_enabled() -> None:
    FeatureFlags().with_enabled(Feature.SLICES).validate_enabled(Feature.SLICES, _loc())


def test_validate_enabled_raises_when_disabled() -> None:
    with pytest.raises(FatalError) as exc:
        FeatureFlags().validate_enabled(Feature.SLICES, _loc())
    d = exc.value.diagnostic
    assert d.code == "feature-not-enabled"
    assert "slices" in d.message
    assert d.help is not None
    assert "--feature slices" in d.help


def test_cli_names_unique() -> None:
    names = [f.cli_name for f in Feature]
    assert len(names) == len(set(names))


def test_from_name_normalizes() -> None:
    assert (
        Feature.from_name(" Best_Fitting_Number_Inference ")
        is Feature.BEST_FITTING_NUMBER_INFERENCE
    )
    assert Feature.from_name("nope") is None
